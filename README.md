# SDSC5001 · Statistical Machine Learning I

Review collection for MSc Data Science. It covers Topics 1–9 and includes lecture slides, interactive labs, exam practice, assignments with official solutions, and Team 100019's apartment rents project.

[Open the review site](https://wh1720184836-oss.github.io/sdsc5001-review/) · [Download the full repository ZIP](https://github.com/wh1720184836-oss/sdsc5001-review/archive/refs/heads/main.zip)

## Download and use

| What you need | How to open it |
| --- | --- |
| One HTML file | Use **Download offline index.html** on the [home page](https://wh1720184836-oss.github.io/sdsc5001-review/). Open the downloaded file in a browser. The review notes and two-page formula sheet work offline. The remaining links use the published site when the files are absent locally. |
| All materials | Download and extract the ZIP. Open `index.html` inside the extracted folder. Keep the `study/` and `assets/` folders in place so lecture previews, PDFs, and labs can open locally. |
| A link for your website | Link to the [GitHub Pages home page](https://wh1720184836-oss.github.io/sdsc5001-review/). |

## Review and practice

| Resource | Contents |
| --- | --- |
| [Topics 1–9 review notes](study/quick-review.html) | Chinese explanations and interactive checks |
| [Course practice bank](study/practice-bank.html) | English practice questions and worked answers |
| [Mock exam bank](study/mock-exam.html) | Exam-style questions, answers and explanations |
| [Current formula sheet](assets/reference/cheatsheet.pdf) | Two-page English A4 landscape reference |
| [Sketch practice](assets/reference/sketch-practice.pdf) | Worked diagrams and how to draw them |
| [Course summary and final exam](assets/reference/course-summary.pptx) | Original summary presentation |
| [Earlier review sheets](archive.html) | PDF archive |

## Lectures

Each deck has an online slide reader, a full PDF, and the original PowerPoint file.

| Topic | Read online | PDF | Original |
| --- | --- | --- | --- |
| 1. Probability and Statistics | [Slides](https://wh1720184836-oss.github.io/sdsc5001-review/slides.html?topic=1) | [PDF](assets/slides/topic-1.pdf) | [PPTX](assets/slides/topic-1.pptx) |
| 2. Data Exploration | [Slides](https://wh1720184836-oss.github.io/sdsc5001-review/slides.html?topic=2) | [PDF](assets/slides/topic-2.pdf) | [PPTX](assets/slides/topic-2.pptx) |
| 3. Statistical Machine Learning | [Slides](https://wh1720184836-oss.github.io/sdsc5001-review/slides.html?topic=3) | [PDF](assets/slides/topic-3.pdf) | [PPTX](assets/slides/topic-3.pptx) |
| 4. Linear Regression | [Slides](https://wh1720184836-oss.github.io/sdsc5001-review/slides.html?topic=4) | [PDF](assets/slides/topic-4.pdf) | [PPTX](assets/slides/topic-4.pptx) |
| 5. Model Selection and Regularization | [Slides](https://wh1720184836-oss.github.io/sdsc5001-review/slides.html?topic=5) | [PDF](assets/slides/topic-5.pdf) | [PPTX](assets/slides/topic-5.pptx) |
| 6. Classification | [Slides](https://wh1720184836-oss.github.io/sdsc5001-review/slides.html?topic=6) | [PDF](assets/slides/topic-6.pdf) | [PPTX](assets/slides/topic-6.pptx) |
| 7. Moving Beyond Linearity | [Slides](https://wh1720184836-oss.github.io/sdsc5001-review/slides.html?topic=7) | [PDF](assets/slides/topic-7.pdf) | [PPTX](assets/slides/topic-7.pptx) |
| 8. Trees and Ensembles | [Slides](https://wh1720184836-oss.github.io/sdsc5001-review/slides.html?topic=8) | [PDF](assets/slides/topic-8.pdf) | [PPTX](assets/slides/topic-8.pptx) |
| 9. Support Vector Machines | [Slides](https://wh1720184836-oss.github.io/sdsc5001-review/slides.html?topic=9) | [PDF](assets/slides/topic-9.pdf) | [PPTX](assets/slides/topic-9.pptx) |

## Interactive course labs

| Lab | What to try |
| --- | --- |
| [Scatter Explorer](study/labs/exploration-lab.html) | Change the scatterplot controls and compare the point cloud with the marginal distributions. |
| [Exploring Data](study/labs/exploring-data.html) | Compare histograms, scatterplots and grouped views. Look for differences between pooled and within-group associations. |
| [Statistical Learning](study/labs/statistical-learning.html) | Vary model flexibility and read training and test error together. Use the KNN and cross-validation exercises to see how model selection changes predictions. |

## Assignments

| Assignment | Questions | Official solution |
| --- | --- | --- |
| 1 | [PDF](assets/assignments/assignment-1.pdf) | [PDF](assets/assignments/solution-1.pdf) |
| 2 | [PDF](assets/assignments/assignment-2.pdf) | [PDF](assets/assignments/solution-2.pdf) |
| 3 | [PDF](assets/assignments/assignment-3.pdf) | [PDF](assets/assignments/solution-3.pdf) |

## Group project

**What Determines Apartment Rents?** Team 100019 used grouped validation to compare linear models, a spline-based GAM, and tree ensembles on historical US apartment listings. See the [project page](https://wh1720184836-oss.github.io/sdsc5001-review/project.html), [report and appendix](assets/project/report-and-appendix.pdf), [proposal](assets/project/proposal.pdf), and [analysis files with reproduction instructions](assets/project/README.md).

## Repository structure and maintenance

```text
index.html          Standalone home page with embedded notes and formula sheet
slides.html         Lecture reader
archive.html        Course summary and PDF archive
project.html        Group project overview
study/              HTML review notes, exercises and labs
assets/slides/      Original PPTX, PDF exports and WebP slide previews
assets/reference/   Current reference PDFs, summary PPTX and archived sheets
assets/assignments/ Assignment questions and official solutions
assets/project/     Public project files, analysis code and aggregate results
tools/              Home page template and standalone HTML builder
```

After modifying the home page template, shared styles, embedded notes, or formula sheet, run `python tools/build_site.py` and commit the generated `index.html` and `archive.html`. Run `python -m http.server 8000` from the repository root for a local HTTP preview. GitHub Pages serves the root of `main`.

Lecture materials, assignment solutions, and the interactive labs are course resources. The rent project is credited to Team 100019, with the dataset credited separately on the project page. Scatter Explorer uses a bundled copy of D3 v7.9.0. [D3 license](assets/vendor/d3-LICENSE.txt)
