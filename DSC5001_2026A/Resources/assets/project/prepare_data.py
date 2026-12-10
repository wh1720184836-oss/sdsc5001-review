from pathlib import Path
from collections import Counter
import hashlib, json, platform, re, sys
from importlib.metadata import version
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
from matplotlib import font_manager, colors
import seaborn as sns
from scipy.stats import spearmanr
from sklearn.model_selection import GroupShuffleSplit
from IPython.display import display, Markdown

SEED = 100019
# 也可改成原始 CSV 的绝对路径；默认同时兼容从项目根目录启动。
DATA_RELATIVE = Path('apartment+for+rent+classified/apartments_for_rent_classified_100K.csv')
candidates = [Path.cwd(), Path.cwd() / 'group_project', Path.cwd().parent]
PROJECT = next((p for p in candidates if (p / DATA_RELATIVE).is_file()), None)
if PROJECT is None:
    raise FileNotFoundError('找不到 100K CSV，请修改 DATA_RELATIVE 或从 group_project 启动。')
DATA_PATH = PROJECT / DATA_RELATIVE
OUT = PROJECT / 'eda_outputs'
FIG = OUT / 'figures'
FIG.mkdir(parents=True, exist_ok=True)
pd.set_option('display.max_columns', 14)
pd.set_option('display.max_rows', 30)
pd.set_option('display.float_format', lambda x: f'{x:,.3f}')

sns.set_theme(style='whitegrid', palette='deep', context='notebook')
font_paths = [
    '/System/Library/Fonts/Supplemental/Arial Unicode.ttf',
    '/System/Library/Fonts/Hiragino Sans GB.ttc',
    'C:/Windows/Fonts/msyh.ttc',
    '/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc',
]
for fp in font_paths:
    if Path(fp).exists():
        font_manager.fontManager.addfont(fp)
        plt.rcParams['font.family'] = [font_manager.FontProperties(fname=fp).get_name(), 'DejaVu Sans']
        break
else:
    print('未检测到中文字体；如图中文字缺失，请安装 Noto Sans CJK 后重新运行。')
plt.rcParams.update({'axes.unicode_minus': False, 'figure.dpi': 110,
                     'savefig.dpi': 160, 'axes.spines.top': False,
                     'axes.spines.right': False, 'font.size': 10})
BLUE, TEAL, ORANGE = '#315B7D', '#25877D', '#C47C34'
figure_files = []
def finish(fig, name):
    fig.tight_layout()
    fig.savefig(FIG / f'{name}.png', bbox_inches='tight')
    figure_files.append(f'figures/{name}.png')
    plt.show()
    plt.close(fig)
def explain(text):
    display(Markdown(text))
def save_table(frame, name):
    frame.to_csv(OUT / f'{name}.csv', index=False, encoding='utf-8-sig')

print('Python:', platform.python_version())
print('原始文件:', DATA_PATH)
print('输出目录:', OUT)

source_sha256 = hashlib.sha256(DATA_PATH.read_bytes()).hexdigest()
raw = pd.read_csv(DATA_PATH, sep=';', encoding='cp1252',
                  dtype={'id': 'string'}, keep_default_na=False,
                  na_values=['', 'null', 'NULL', 'NaN', 'nan', 'N/A'], low_memory=False)
required = {'id', 'category', 'price', 'price_type', 'currency', 'square_feet',
            'bedrooms', 'bathrooms', 'cityname', 'state', 'amenities', 'title',
            'body', 'latitude', 'longitude', 'address', 'time', 'source'}
assert required.issubset(raw.columns)
assert len(raw) > 90_000, '当前文件不像 100K 版本，请核对路径。'
raw_profile = pd.DataFrame({
    '字段': raw.columns, '类型': raw.dtypes.astype(str).values,
    '缺失数': raw.isna().sum().values,
    '缺失率_pct': (raw.isna().mean().values * 100),
    '非缺失不同值数': raw.nunique(dropna=True).values,
})
display(raw_profile)
save_table(raw_profile, '01_raw_profile')
explain(f'**原始数据：{len(raw):,} 条 × {raw.shape[1]} 列。** '
        f'完全重复行 {raw.duplicated().sum():,} 条；重复 ID（首条以外）{raw.id.duplicated().sum():,} 条。'
        f'\n\n文件 SHA-256：`{source_sha256}`。此指纹用于确认组员使用相同原始文件。')
for c in ['category', 'currency', 'price_type']:
    display(raw[c].value_counts(dropna=False).rename_axis(c).reset_index(name='记录数'))

miss = raw_profile[raw_profile['缺失数'] > 0].sort_values('缺失率_pct')
fig, ax = plt.subplots(figsize=(9, 4.8))
ax.barh(miss['字段'], miss['缺失率_pct'], color=BLUE)
ax.set(xlabel='缺失比例（%）', title=f'图 1 · 原始数据缺失情况（n={len(raw):,}）')
ax.set_xlim(0, 105)
for y, p in enumerate(miss['缺失率_pct']):
    ax.text(p + 1, y, '<0.1%' if 0 < p < .1 else f'{p:.1f}%', va='center', fontsize=9)
finish(fig, '01_missingness')
explain(f'**解读：**地址缺失率为 {raw.address.isna().mean():.1%}，不适合作为必须完整的筛选条件。'
        f'设施缺失率为 {raw.amenities.isna().mean():.1%}，宠物政策缺失率为 {raw.pets_allowed.isna().mean():.1%}。'
        '缺失可能与发布平台的填写习惯有关，不能把“未填写”视为“没有”。本项目保留设施缺失标记，不对全部字段做整行删除。')

df = raw.copy()
df['_raw_row'] = np.arange(len(df)) + 2  # CSV 第 1 行为列名
audit, exclusions, repairs = [], [], []
def retain(mask, step):
    global df
    mask = pd.Series(mask, index=df.index).fillna(False).astype(bool)
    before = len(df)
    removed = df.loc[~mask, ['_raw_row', 'id']].copy()
    removed['reason'] = step
    exclusions.append(removed)
    df = df.loc[mask].copy()
    audit.append({'步骤': step, '处理前': before, '删除数': before-len(df), '处理后': len(df)})

retain(~df.duplicated(subset=raw.columns.tolist()), '删除完全重复记录')
df['time'] = pd.to_numeric(df['time'], errors='coerce')
df = df.sort_values(['time', '_raw_row'], kind='stable', na_position='first')
retain(~df.duplicated('id', keep='last'), '相同 ID 保留最新版本')
for c in ['category', 'currency', 'price_type', 'cityname', 'state', 'address', 'source']:
    df[c] = df[c].astype('string').str.strip().str.replace(r'\s+', ' ', regex=True)
    df[c] = df[c].mask(df[c].eq(''))
df['currency'] = df['currency'].str.upper()
df['state'] = df['state'].str.upper()
retain(df['category'].str.lower().eq('housing/rent/apartment'), '仅保留公寓出租')
retain(df['currency'].eq('USD'), '仅保留 USD')
retain(df['price_type'].str.lower().eq('monthly'), '仅保留明确月租')
for c in ['price', 'square_feet', 'bedrooms', 'bathrooms', 'latitude', 'longitude']:
    df[c] = pd.to_numeric(df[c], errors='coerce')
retain(df.price.notna() & np.isfinite(df.price) & df.price.gt(0), '租金必须有效且大于 0')
retain(df.square_feet.notna() & np.isfinite(df.square_feet) & df.square_feet.gt(0), '面积必须有效且大于 0')

def null_invalid(col, invalid, reason):
    invalid = invalid.fillna(False)
    repairs.append({'字段': col, '修改数': int(invalid.sum()), '规则': reason})
    df.loc[invalid, col] = np.nan if pd.api.types.is_numeric_dtype(df[col]) else pd.NA
null_invalid('bedrooms', df.bedrooms.notna() &
             (~np.isfinite(df.bedrooms) | df.bedrooms.lt(0) | df.bedrooms.mod(1).ne(0)), '负数/非整数/非有限值置缺失，保留 0')
null_invalid('bathrooms', df.bathrooms.notna() &
             (~np.isfinite(df.bathrooms) | df.bathrooms.lt(0)), '负数/非有限值置缺失，保留合理小数')
valid_states = set('AL AK AZ AR CA CO CT DE FL GA HI ID IL IN IA KS KY LA ME MD MA MI MN MS MO MT NE NV NH NJ NM NY NC ND OH OK OR PA RI SC SD TN TX UT VT VA WA WV WI WY DC'.split())
null_invalid('state', df.state.notna() & ~df.state.isin(valid_states), '仅识别 50 州与 DC；其他代码置缺失')
for c, lo, hi in [('latitude', -90, 90), ('longitude', -180, 180)]:
    null_invalid(c, df[c].notna() & ~df[c].between(lo, hi), '超出全球经纬度范围置缺失')
df['cityname'] = df.cityname.str.title()
df['city_key'] = df.state.fillna('UNKNOWN') + ' | ' + df.cityname.fillna('Unknown')
df['location_missing'] = (df.state.isna() | df.cityname.isna()).astype('int8')
df['_title_norm'] = df.title.fillna('').astype(str).str.lower().str.replace(r'\s+', ' ', regex=True).str.strip()
df['_body_norm'] = df.body.fillna('').astype(str).str.lower().str.replace(r'\s+', ' ', regex=True).str.strip()
signature_cols = [c for c in raw.columns if c not in ['id', 'time', 'source', 'price_display', 'title', 'body']]
signature_cols += ['_title_norm', '_body_norm']
retain(~df.duplicated(signature_cols, keep='last'), '删除跨 ID 的严格相同广告')
df = df.sort_values('_raw_row').reset_index(drop=True)
df['listing_date'] = pd.to_datetime(df.time, unit='s', utc=True, errors='coerce')
audit_df = pd.DataFrame(audit)
exclusion_df = pd.concat(exclusions, ignore_index=True)
repair_df = pd.DataFrame(repairs)
display(audit_df)
display(repair_df)
save_table(audit_df, '02_cleaning_audit')
save_table(exclusion_df, '03_excluded_records')
save_table(repair_df, '04_field_repairs')
assert len(raw) - len(df) == audit_df['删除数'].sum() == len(exclusion_df)
assert df.id.is_unique and df.price.gt(0).all() and df.square_feet.gt(0).all()
explain(f'**清洗结果：保留 {len(df):,} 条，删除 {len(raw)-len(df):,} 条，保留率 {len(df)/len(raw):.2%}。** '
        '逐条排除记录及字段修复日志已导出。所有删除均有单一归属步骤，数量可与原始样本核对。')

fig, ax = plt.subplots(figsize=(10, 4.5))
vals = audit_df['删除数'].to_numpy()
ax.barh(audit_df['步骤'], vals, color=TEAL)
ax.invert_yaxis()
ax.set(xlabel='本步骤删除的记录数', title='图 2 · 清洗流程中的样本损失')
ax.set_xlim(0, max(vals.max() * 1.2, 1))
for i, v in enumerate(vals): ax.text(v + max(vals.max()*.01, .1), i, f'{v:,}', va='center')
finish(fig, '02_cleaning_flow')

address_norm = df.address.fillna('').str.lower().str.replace(r'[^\w\s]', '', regex=True).str.replace(r'\s+', ' ', regex=True).str.strip()
has_address = address_norm.ne('') & df.location_missing.eq(0)
geo_key = df.latitude.round(4).astype('string').fillna('?') + '|' + df.longitude.round(4).astype('string').fillna('?')
group_key = 'id|' + df.id.astype('string')
has_body = df['_body_norm'].str.len().ge(40)
group_key.loc[has_body] = 'body|' + df.loc[has_body, 'city_key'] + '|' + geo_key[has_body] + '|' + df.loc[has_body, '_body_norm']
group_key.loc[has_address] = 'address|' + df.loc[has_address, 'city_key'] + '|' + address_norm[has_address]
df['property_group'] = group_key.map(lambda x: hashlib.sha256(str(x).encode()).hexdigest()[:24])
splitter = GroupShuffleSplit(n_splits=1, test_size=.20, random_state=SEED)
train_idx, test_idx = next(splitter.split(df, groups=df.property_group))
df['split'] = 'train'
df.loc[test_idx, 'split'] = 'test'
train_groups = set(df.loc[train_idx, 'property_group'])
test_groups = set(df.loc[test_idx, 'property_group'])
assert train_groups.isdisjoint(test_groups)
split_summary = df.groupby('split').agg(记录数=('id','size'), 房源组数=('property_group','nunique'))
split_summary['记录比例_pct'] = split_summary['记录数'] / len(df) * 100
display(split_summary)
group_sizes = df.groupby('property_group').size()
display(pd.DataFrame({'指标':['总房源组数','包含多条广告的组数','最大组记录数'],
                      '值':[len(group_sizes),int(group_sizes.gt(1).sum()),int(group_sizes.max())]}))
train_city_set = set(df.loc[train_idx, 'city_key'])
unseen_city_rate = (~df.loc[test_idx, 'city_key'].isin(train_city_set)).mean()
explain(f'训练/测试房源组交集为 **0**。测试集中 {unseen_city_rate:.2%} 的记录属于训练中未出现的城市标识。'
        '城市编码应支持未知类别；不要为了获得更漂亮的结果反复更换随机种子。')
save_table(df[['id', '_raw_row', 'property_group', 'split']], '05_split_assignment')
save_table(split_summary.reset_index(), '06_split_summary')

NULL_AMENITIES = {'', 'none', 'null', 'nan', 'n/a', 'unknown'}
def parse_amenities(x):
    if pd.isna(x): return None
    tokens = {re.sub(r'\s+', ' ', v.strip()).lower() for v in str(x).split(',')}
    tokens -= NULL_AMENITIES
    return tokens or None

amenity_sets = df.amenities.map(parse_amenities)
df['amenities_missing'] = amenity_sets.isna().astype('int8')
df['amenity_count'] = amenity_sets.map(lambda s: float(len(s)) if s is not None else np.nan)
counts = Counter(token for s in amenity_sets.loc[train_idx] if s is not None for token in s)
top_amenities = [k for k,v in sorted(counts.items(), key=lambda kv: (-kv[1],kv[0]))[:15]]
amenity_map = {a: 'amenity_' + re.sub(r'[^a-z0-9]+', '_', a).strip('_') for a in top_amenities}
assert len(set(amenity_map.values())) == len(amenity_map)
for a, col in amenity_map.items():
    df[col] = pd.array([pd.NA if s is None else int(a in s) for s in amenity_sets], dtype='Int8')
amenity_vocab = pd.DataFrame([{'设施':a,'特征列':c,'训练集报告数':counts[a]} for a,c in amenity_map.items()])
display(amenity_vocab)
save_table(amenity_vocab, '07_amenity_vocabulary')

# 仅作核查标记，不作为默认特征，也不据此删除主样本。
df['flag_extreme_review'] = ((~df.price.between(100,10000)) | (~df.square_feet.between(100,5000)) |
                             df.bedrooms.gt(8) | df.bathrooms.gt(8)).astype('int8')
train = df.loc[df.split.eq('train')].copy()
test = df.loc[df.split.eq('test')].copy()
# 目标派生变量只存在于训练 EDA 副本中，不写入建模数据或特征白名单。
eda = train.copy()
eda['rent_per_sqft'] = eda.price / eda.square_feet
eda['log_price'] = np.log(eda.price)
eda['log_area'] = np.log(eda.square_feet)
display(eda[['price','square_feet','bedrooms','bathrooms','amenity_count','rent_per_sqft']]
        .describe(percentiles=[.01,.25,.5,.75,.99]).T)

price_cap = eda.price.quantile(.99)
area_cap = eda.square_feet.quantile(.99)
fig, axes = plt.subplots(1, 3, figsize=(15,4.2))
axes[0].hist(eda.loc[eda.price.le(price_cap),'price'], bins=50, color=BLUE)
axes[0].set(title=f'月租金主体（≤P99；隐藏 {(eda.price>price_cap).sum():,} 条）', xlabel='月租金（美元）', ylabel='广告数')
axes[1].hist(eda.log_price, bins=60, color=TEAL)
axes[1].set(title='全范围 log(月租金)', xlabel='自然对数月租金', ylabel='广告数')
axes[2].hist(eda.loc[eda.square_feet.le(area_cap),'square_feet'], bins=50, color=ORANGE)
axes[2].set(title=f'面积主体（≤P99；隐藏 {(eda.square_feet>area_cap).sum():,} 条）', xlabel='面积（平方英尺）', ylabel='广告数')
fig.suptitle(f'图 3 · 租金与面积的分布（训练集 n={len(eda):,}）', y=1.04, fontsize=14)
finish(fig, '03_distributions')
explain(f'**解读：**训练集月租金中位数为 **${eda.price.median():,.0f}**，均值为 **${eda.price.mean():,.0f}**；'
        f'面积中位数为 **{eda.square_feet.median():,.0f} 平方英尺**。'
        f'租金 P99 为 ${price_cap:,.0f}，最大值为 ${eda.price.max():,.0f}。'
        '均值与中位数、主体与尾部的差异提示应检查右偏与极端广告；可在后续比较原租金与对数租金模型，'
        '但最终预测误差仍应回到美元尺度评估。对数图更集中不等于模型残差已符合正态。')

visible = eda.price.le(price_cap) & eda.square_feet.le(area_cap)
area_bins = pd.qcut(eda.square_feet, q=10, duplicates='drop')
binned = eda.groupby(area_bins, observed=True).agg(
    面积中位数=('square_feet','median'), 租金中位数=('price','median'),
    租金Q1=('price',lambda x:x.quantile(.25)), 租金Q3=('price',lambda x:x.quantile(.75)),
    单位租金中位数=('rent_per_sqft','median'), 样本量=('id','size'))
fig, axes = plt.subplots(1,2,figsize=(13,4.8))
hb = axes[0].hexbin(eda.loc[visible,'square_feet'],eda.loc[visible,'price'],
                    gridsize=42,mincnt=1,bins='log',cmap='Blues')
fig.colorbar(hb,ax=axes[0],label='每格广告数（对数色阶）')
axes[0].set(xlabel='面积（平方英尺）',ylabel='月租金（美元）',title=f'主体范围密度图（隐藏 {(~visible).sum():,} 条）')
axes[1].plot(binned['面积中位数'],binned['租金中位数'],'o-',color=TEAL,label='分箱中位数')
axes[1].fill_between(binned['面积中位数'],binned['租金Q1'],binned['租金Q3'],color=TEAL,alpha=.16,label='分箱 Q1–Q3')
axes[1].set(xlabel='面积分箱的中位数（平方英尺）',ylabel='月租金（美元）',title='全部训练记录参与分箱统计')
axes[1].legend()
fig.suptitle('图 4 · 面积与总租金',y=1.02,fontsize=14)
finish(fig,'04_area_rent')
display(binned.reset_index(drop=True))
save_table(binned.reset_index(drop=True),'08_area_bins')
rho_area = spearmanr(eda.square_feet,eda.price).statistic
explain(f'**解读：**面积与总租金的 Spearman 秩相关为 **{rho_area:.3f}**。'
        '同一面积附近仍有较大的租金差异，面积不足以独自解释价格。'
        '曲线随面积的增幅是否恒定，是后续 GAM 需要检验的问题；本图没有控制城市，也没有检验非线性显著性。')

eligible_cities = eda.loc[eda.location_missing.eq(0),'city_key'].value_counts()
top_cities = eligible_cities.head(4).index.tolist()
fig, axes = plt.subplots(1,2,figsize=(13,4.7))
axes[0].plot(binned['面积中位数'],binned['单位租金中位数'],'o-',color=BLUE)
axes[0].set(xlabel='面积分箱中位数（平方英尺）',ylabel='月租金 / 平方英尺（美元）',title='总体：十分位分箱中位数')
for city in top_cities:
    sub=eda.loc[eda.city_key.eq(city)].copy()
    g=sub.groupby(pd.qcut(sub.square_feet,6,duplicates='drop'),observed=True).agg(
        area=('square_feet','median'),ppsf=('rent_per_sqft','median'),n=('id','size'))
    g=g[g.n.ge(30)]
    axes[1].plot(g.area,g.ppsf,'o-',label=city,markersize=4)
axes[1].set(xlabel='城市内面积分箱中位数（平方英尺）',ylabel='月租金 / 平方英尺（美元）',title='样本最多的 4 个城市：各自六分箱')
axes[1].legend(fontsize=8)
fig.suptitle('图 5 · 大房子的单位面积租金是否更低？',y=1.02,fontsize=14)
finish(fig,'05_unit_rent')
rho_unit=spearmanr(eda.square_feet,eda.rent_per_sqft).statistic
explain(f'**解读：**总体最小与最大面积分箱的单位租金中位数分别为 '
        f'**${binned["单位租金中位数"].iloc[0]:.2f}** 和 **${binned["单位租金中位数"].iloc[-1]:.2f}**；'
        f'面积与单位租金的秩相关为 **{rho_unit:.3f}**。'
        '右图用于检查总体趋势是否可能由城市构成差异驱动；只展示高样本城市，并不代表全国所有城市。'
        '\n\n**解释边界：**单位租金的分母就是面积，负相关可能部分来自比率的数学结构。'
        '应结合总租金的 GAM 曲线或 log–log 模型进一步验证，不能单凭此图认定“大户型折扣”或因果效应。')

city_counts=eda.loc[eda.location_missing.eq(0),'city_key'].value_counts()
selected=city_counts[city_counts.ge(100)].head(12).index
city_stats=eda[eda.city_key.isin(selected)].groupby('city_key').agg(
    n=('id','size'),租金中位数=('price','median'),面积中位数=('square_feet','median'))
order=city_stats.sort_values('租金中位数').index.tolist()
fig, axes=plt.subplots(1,2,figsize=(14,6),gridspec_kw={'width_ratios':[2,1]})
sns.boxplot(data=eda[eda.city_key.isin(selected)],y='city_key',x='price',order=order,
            showfliers=False,color='#AFC7D9',ax=axes[0])
axes[0].set(xlabel='月租金（美元）',ylabel='',title='样本最多的 12 城市：租金分布')
axes[1].barh(range(len(order)),city_stats.loc[order,'n'],color=TEAL)
axes[1].set_yticks(range(len(order)),order)
axes[1].invert_yaxis()
axes[1].set(xlabel='训练集广告数',title='相同城市顺序的样本量')
fig.suptitle('图 6 · 高样本城市之间的租金差异',y=1.02,fontsize=14)
finish(fig,'06_city_comparison')
display(city_stats.sort_values('n',ascending=False))
save_table(city_stats.reset_index(),'09_city_summary')
explain(f'**解读：**上述城市的租金中位数从 **${city_stats["租金中位数"].min():,.0f}** '
        f'到 **${city_stats["租金中位数"].max():,.0f}**。城市之间存在明显构成差异，因此面积与设施分析需要控制位置。'
        '这些城市按广告数量入选，不能解释为美国最贵或最便宜城市排行榜。')

on_map=eda.latitude.between(24,50) & eda.longitude.between(-125,-66)
fig, axes=plt.subplots(1,2,figsize=(14,5))
hb=axes[0].hexbin(eda.loc[on_map,'longitude'],eda.loc[on_map,'latitude'],
                 gridsize=60,mincnt=1,bins='log',cmap='viridis')
fig.colorbar(hb,ax=axes[0],label='每格广告数（对数色阶）')
axes[0].set(xlabel='经度',ylabel='纬度',title=f'美国本土坐标密度（未显示 {(~on_map).sum():,} 条）')
axes[0].grid(False)
state_counts=eda.state.value_counts().head(12).sort_values()
axes[1].barh(state_counts.index,state_counts.values,color=BLUE)
axes[1].set(xlabel='训练集广告数',title='样本最多的 12 个州')
fig.suptitle('图 7 · 地理覆盖与样本集中度',y=1.02,fontsize=14)
finish(fig,'07_geographic_coverage')
explain(f'**解读：**训练集记录最多的 3 个州占全部训练广告的 '
        f'**{eda.state.value_counts().head(3).sum()/len(eda):.1%}**。'
        '这是一份平台广告样本，不是按美国人口或出租住房存量加权抽样。'
        '坐标图没有行政边界；阿拉斯加、夏威夷、缺失或本土范围外坐标仅未显示，不因画图而删除。')

room=eda.copy()
room['卧室组']=room.bedrooms.map(lambda v:'缺失' if pd.isna(v) else ('5+' if v>=5 else f'{v:g}'))
room['卫生间组']=room.bathrooms.map(lambda v:'缺失' if pd.isna(v) else ('3+' if v>=3 else f'{v:g}'))
fig,axes=plt.subplots(1,2,figsize=(13,4.8))
for ax,c in zip(axes,['卧室组','卫生间组']):
    order=sorted([v for v in room[c].unique() if v!='缺失'],key=lambda v:float(v.rstrip('+')))
    if '缺失' in set(room[c]): order.append('缺失')
    sns.boxplot(data=room,x=c,y='price',order=order,showfliers=False,color='#BDD5CE',ax=ax)
    ns=room[c].value_counts()
    ax.set_xticks(range(len(order)),[f'{v}\nn={ns[v]:,}' for v in order],fontsize=8)
    ax.set(ylabel='月租金（美元）',xlabel=c,title=f'按{c}比较租金（不显示离群点标记）')
fig.suptitle('图 8 · 房间配置与租金',y=1.02,fontsize=14)
finish(fig,'08_rooms')
explain(f'**解读：**训练集中保留 **{eda.bedrooms.eq(0).sum():,}** 条 0 卧室记录，以及 '
        f'**{(eda.bathrooms.notna() & eda.bathrooms.mod(1).ne(0)).sum():,}** 条非整数卫生间记录。'
        '这些不是应自动删除的数据错误。图中各组样本量与分布宽度不同，后续应在控制面积和城市后再估计房间配置的额外解释力。')

amenity_rows=[]
known_n=int(eda.amenities_missing.eq(0).sum())
for a,c in amenity_map.items():
    present=eda[c].eq(1).fillna(False)
    absent=eda[c].eq(0).fillna(False)
    p=eda.loc[present,'price']; q=eda.loc[absent,'price']
    amenity_rows.append({'amenity':a,'reported_n':len(p),'not_listed_n':len(q),
                        'prevalence_known':len(p)/known_n,
                        'median_reported':p.median(),'median_not_listed':q.median(),
                        'median_gap':p.median()-q.median()})
amenity_stats=pd.DataFrame(amenity_rows)
fig,axes=plt.subplots(1,2,figsize=(14,6))
freq=amenity_stats.sort_values('prevalence_known')
axes[0].barh(freq.amenity,freq.prevalence_known*100,color=TEAL)
axes[0].set(xlabel='有设施信息的广告中列出比例（%）',title=f'常见设施（有效分母 n={known_n:,}）')
gap=amenity_stats.sort_values('median_gap')
axes[1].barh(gap.amenity,gap.median_gap,color=[TEAL if x>=0 else ORANGE for x in gap.median_gap])
axes[1].axvline(0,color='grey',lw=1)
axes[1].set(xlabel='列出组 - 未列出组的租金中位数（美元）',title='未调整的组间差异；不是设施溢价')
fig.suptitle('图 9 · 设施频率与原始租金差异',y=1.02,fontsize=14)
finish(fig,'09_amenities')
display(amenity_stats)
save_table(amenity_stats,'10_amenity_summary')
explain(f'**解读：**训练集中有设施信息的广告为 **{known_n:,}** 条；'
        f'未报告比例为 **{eda.amenities_missing.mean():.1%}**。'
        '右图比较的是“有填写且列出该设施”与“有填写但未列出该设施”，排除了整条设施未报告的记录。'
        '某项设施对应负差异，也不能解释成该设施会降低租金；位置、面积、平台与设施组合都可能混杂。')

am=eda.copy()
am['设施数量组']=pd.cut(am.amenity_count,bins=[-1,0,3,6,10,15,np.inf],
                         labels=['0','1–3','4–6','7–10','11–15','16+']).astype('string').fillna('未报告')
order=[x for x in ['0','1–3','4–6','7–10','11–15','16+','未报告'] if x in set(am['设施数量组'])]
fig,axes=plt.subplots(1,2,figsize=(13,4.8))
sns.boxplot(data=am,x='设施数量组',y='price',order=order,showfliers=False,color='#AFC7D9',ax=axes[0])
axes[0].set(xlabel='广告中列出的设施数量',ylabel='月租金（美元）',title='设施数量与租金（隐藏离群点标记）')
src=eda.groupby('source',dropna=False).agg(n=('id','size'),missing=('amenities_missing','mean')).sort_values('n',ascending=False).head(8)
axes[1].barh(src.index.astype(str),src.missing*100,color=ORANGE)
axes[1].invert_yaxis()
axes[1].set(xlabel='设施未报告比例（%）',title='样本最多的 8 个平台：填写差异',xlim=(0,105))
for y,(_,r) in enumerate(src.iterrows()):axes[1].text(r['missing']*100+1,y,f'n={int(r["n"]):,}',va='center',fontsize=8)
fig.suptitle('图 10 · 设施报告机制',y=1.02,fontsize=14)
finish(fig,'10_amenity_reporting')
explain('**解读：**设施数量是广告披露程度与实际配置的混合指标；平台之间不同的未报告比例说明缺失机制需要单独关注。'
        '本 Notebook 不声称缺失属于 MCAR/MAR/MNAR。建议模型组比较是否加入设施缺失标记，并由稳健性组检查按平台分组的误差。')

corr_cols=['price','square_feet','bedrooms','bathrooms','amenity_count']
corr=eda[corr_cols].corr(method='spearman')
valid=eda[corr_cols].notna().astype('int64')
pair_n=valid.T @ valid
fig,ax=plt.subplots(figsize=(7.5,6))
sns.heatmap(corr,annot=True,fmt='.2f',vmin=-1,vmax=1,center=0,cmap='vlag',square=True,ax=ax)
ax.set_title('图 11 · 训练集 Spearman 相关矩阵')
finish(fig,'11_correlations')
display(pair_n.rename_axis('每对变量有效样本量'))
save_table(corr.reset_index(),'11_spearman_correlations')
explain(f'**解读：**卧室数与面积的秩相关为 **{corr.loc["bedrooms","square_feet"]:.3f}**，'
        f'卫生间数与面积为 **{corr.loc["bathrooms","square_feet"]:.3f}**。'
        '这解释了为什么不能直接把房间分组中的租金差异称为房间溢价。'
        '也不应仅凭两两相关就删除卧室或卫生间，因为它们正是增量解释力研究的对象。')

fig,axes=plt.subplots(1,2,figsize=(13,4.5))
sc=eda.source.fillna('Unknown').value_counts().head(8).sort_values()
axes[0].barh(sc.index,sc.values,color=BLUE)
axes[0].set(xlabel='广告数',title='训练集主要来源平台')
month_counts=eda.listing_date.dt.strftime('%Y-%m').value_counts().sort_index()
axes[1].bar(month_counts.index,month_counts.values,color=TEAL)
axes[1].tick_params(axis='x',rotation=45)
axes[1].set(xlabel='挂牌时间戳所在月份（UTC）',ylabel='广告数',title='时间覆盖')
fig.suptitle('图 12 · 数据来源与历史时间范围',y=1.02,fontsize=14)
finish(fig,'12_source_time')
explain(f'**解读：**训练记录时间戳范围为 **{eda.listing_date.min():%Y-%m-%d} 至 {eda.listing_date.max():%Y-%m-%d}（UTC）**。'
        f'最大来源平台占比为 **{eda.source.value_counts().iloc[0]/len(eda):.1%}**。'
        '时间戳可能反映发布/抓取节奏；不能把月份、小时与租金的关联直接解释成市场周期，'
        '也不能用这份历史样本声称获得当前市场租金水平。')

extreme=eda.sort_values(['flag_extreme_review','price','square_feet'],ascending=False)
display(extreme[['id','price','square_feet','bedrooms','bathrooms','city_key','source','flag_extreme_review']].head(12))
display(eda.nlargest(5,'square_feet')[['id','price','square_feet','city_key','source']])
p1,p99=eda.price.quantile([.01,.99]); a1,a99=eda.square_feet.quantile([.01,.99])
scenarios={
    '主分析：完整训练集':eda,
    '固定常见区间（仅诊断）':eda[eda.price.between(100,10000)&eda.square_feet.between(100,5000)],
    '双变量 P1–P99 交集（仅诊断）':eda[eda.price.between(p1,p99)&eda.square_feet.between(a1,a99)],
}
sensitivity=[]
for label,d in scenarios.items():
    sensitivity.append({'方案':label,'n':len(d),'保留比例':len(d)/len(eda),
                        '租金均值':d.price.mean(),'租金中位数':d.price.median(),
                        '单位租金中位数':d.rent_per_sqft.median(),
                        '面积_租金秩相关':spearmanr(d.square_feet,d.price).statistic,
                        '面积_单位租金秩相关':spearmanr(d.square_feet,d.rent_per_sqft).statistic})
sensitivity=pd.DataFrame(sensitivity)
display(sensitivity)
save_table(sensitivity,'12_sensitivity')
explain(f'**解读：**训练集中按核查规则标记的记录有 **{eda.flag_extreme_review.sum():,}** 条。'
        f'三个方案的租金中位数范围为 **${sensitivity["租金中位数"].min():,.0f}–${sensitivity["租金中位数"].max():,.0f}**；'
        f'面积与租金秩相关范围为 **{sensitivity["面积_租金秩相关"].min():.3f}–{sensitivity["面积_租金秩相关"].max():.3f}**。'
        '均值、相关和中位数变化程度应分别判断。极端记录可能是豪宅、录入问题或多套户型广告，'
        '应回查原始正文，不直接把所有极端值当成错误。主数据不按这些敏感性阈值删除。')

base_features=['city_key','square_feet']
room_features=base_features+['bedrooms','bathrooms']
full_features=room_features+['amenity_count','amenities_missing']+list(amenity_map.values())
metadata_cols=['id','_raw_row','property_group','split','source','listing_date','flag_extreme_review']
additional=['cityname','state','latitude','longitude','location_missing']
export_cols=list(dict.fromkeys(metadata_cols+['price']+full_features+additional))
clean=df[export_cols].copy()
for c in ['price','square_feet','bedrooms','bathrooms','latitude','longitude','amenity_count']:
    assert not np.isinf(clean[c].dropna().astype(float)).any(), c
assert 'rent_per_sqft' not in clean.columns and 'log_price' not in clean.columns
assert len(clean)==len(df) and clean.id.is_unique
assert not set(full_features)&{'price','price_display','flag_extreme_review','id','split','property_group'}
assert set(clean.loc[clean.split.eq('train'),'property_group']).isdisjoint(
       set(clean.loc[clean.split.eq('test'),'property_group']))
save_table(clean,'apartments_100K_clean')
manifest={
    'target':'price','target_unit':'USD / month','split_column':'split','group_column':'property_group',
    'random_state':SEED,'M0_location_size':base_features,'M1_add_rooms':room_features,
    'M2_add_amenities':full_features,'optional_geographic_features':['latitude','longitude'],
    'never_use_as_predictors':['price','price_display','rent_per_sqft','log_price','flag_extreme_review',
                              'id','_raw_row','property_group','split','title','body'],
    'amenity_mapping':amenity_map,
    'missing_policy':'Retained. Fit imputation and encoding inside training folds. Amenity NA is unreported.',
    'source_url':'https://archive.ics.uci.edu/dataset/555/apartment+for+rent+classified',
    'source_sha256':source_sha256,
}
(OUT/'feature_manifest.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2),encoding='utf-8')
dictionary=[]
descriptions={
    'id':'原始广告 ID；仅审计','_raw_row':'原始 CSV 物理行号（含表头）','property_group':'近似房源组；分组验证用途',
    'split':'固定 train/test 划分','source':'广告平台；描述与稳健性用途','listing_date':'原始时间戳转 UTC',
    'flag_extreme_review':'极端记录核查标记，使用了目标值，禁止作为预测特征',
    'price':'目标：挂牌月租金，美元','square_feet':'面积，平方英尺','bedrooms':'卧室数；0 保留',
    'bathrooms':'卫生间数；允许小数','city_key':'州代码 | 规范化城市；缺失用 Unknown 标记',
    'cityname':'规范化城市名称','state':'州缩写','latitude':'纬度，度','longitude':'经度，度',
    'location_missing':'州或城市未报告=1','amenity_count':'广告列出的不同设施数量；未报告为 NA',
    'amenities_missing':'设施整条未报告=1',
}
for col in export_cols:
    meaning=descriptions.get(col,'设施指示：1=已列出；0=有填写但未列出；NA=设施未报告')
    role='target' if col=='price' else ('predictor_candidate' if col in full_features+['latitude','longitude','location_missing'] else 'metadata_only')
    dictionary.append({'column':col,'dtype':str(clean[col].dtype),'role':role,'description_zh':meaning,
                       'missing_n':int(clean[col].isna().sum())})
save_table(pd.DataFrame(dictionary),'data_dictionary')
packages=['pandas','numpy','matplotlib','seaborn','scipy','scikit-learn','nbformat','nbclient','ipykernel','nbconvert']
environment={p:version(p) for p in packages}
(OUT/'requirements-tested.txt').write_text('\n'.join(f'{p}=={v}' for p,v in environment.items())+'\n',encoding='utf-8')
run_summary={
    'source_rows':len(raw),'clean_rows':len(clean),'excluded_rows':len(exclusion_df),
    'train_rows':len(eda),'test_rows':len(test),'train_test_group_overlap':0,
    'train_price_median':float(eda.price.median()),'train_area_median':float(eda.square_feet.median()),
    'area_price_spearman':float(rho_area),'area_unit_rent_spearman':float(rho_unit),
    'figure_count':len(figure_files),'figures':figure_files,'source_sha256':source_sha256,
    'python':platform.python_version(),'packages':environment,
}
(OUT/'run_summary.json').write_text(json.dumps(run_summary,ensure_ascii=False,indent=2),encoding='utf-8')
display(pd.DataFrame(dictionary))
print('检查通过：样本守恒、ID 唯一、数值有效、分组不重叠、特征白名单无目标泄漏。')
print('已导出清洗数据、划分、审计、数据字典、特征清单及',len(figure_files),'张 PNG 图。')

explain(f'''## 12. 可用于汇报的中文结论

1. **数据准备完成。** 100K 版本实际读取 {len(raw):,} 条广告，经研究对象筛选、无效值检查和重复广告处理后保留 {len(clean):,} 条。所有样本变化均有逐步日志与原始行号可追溯。
2. **已固定数据划分。** 训练集 {len(eda):,} 条，测试集 {len(test):,} 条；近似房源组没有交叉。由于按组抽样，记录比例为 {len(eda)/len(clean):.2%}/{len(test)/len(clean):.2%}，而非强制逐行 80/20。
3. **租金分布有长尾。** 训练月租金中位数 ${eda.price.median():,.0f}，均值 ${eda.price.mean():,.0f}。高价记录会影响均值与平方误差，后续应比较原尺度与对数尺度方案，并保留异常值敏感性结果。
4. **面积有信息，但不是完整解释。** 面积与租金秩相关 {rho_area:.3f}。总体分箱及城市内图为非线性研究提供线索，仍需 GAM 在控制城市、房间和设施后检验；单位面积租金的下降不能直接当成独立证据。
5. **位置、房间配置与设施需要联合分析。** 城市租金分布不同，房间数与面积相关；设施组间原始差异混合了地段与广告报告机制。应在相同样本上比较 M0→M1→M2，而不是把原始差异称为净溢价。
6. **外推范围有限。** 该数据是历史平台挂牌广告，存在地理集中、重复房源识别不完整、设施未报告和潜在多户型描述等限制；结论针对观察到的广告样本，不是全国代表性估计或因果结论。

**后续分工衔接**：线性回归组做嵌套比较；GAM 组画控制其他变量后的面积曲线；树模型组使用相同划分比较预测误差；稳健性组检查极端值、平台、未知城市与不同分组策略。上述工作尚未在此 Notebook 中完成。
''')