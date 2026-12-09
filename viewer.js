(() => {
  "use strict";
  const select = document.querySelector("#topic");
  const pageInput = document.querySelector("#page");
  const previous = document.querySelector("#previous");
  const next = document.querySelector("#next");
  const slide = document.querySelector("#slide");
  const slideError = document.querySelector("#slide-error");
  const frame = document.querySelector("#frame-link");
  const pdfLink = document.querySelector("#pdf-link");
  const pptLink = document.querySelector("#ppt-link");
  const title = document.querySelector("#deck-title");
  const status = document.querySelector("#page-status");
  const counts = new Map(window.sdsc5001SlideCounts.map(({ topic, slides }) => [topic, slides]));
  let deck = 1;
  let page = 1;

  function applyLocation() {
    const params = new URLSearchParams(window.location.search);
    const requestedDeck = Number(params.get("topic"));
    deck = counts.has(requestedDeck) ? requestedDeck : 1;
    const requestedPage = Number(params.get("page"));
    page = validPage(requestedPage) ? requestedPage : 1;
    showSlide();
  }

  function validPage(candidate) {
    return Number.isInteger(candidate) && candidate >= 1 && candidate <= counts.get(deck);
  }

  function showSlide() {
    select.value = String(deck);
    const topicLabel = select.selectedOptions[0].textContent.trim();
    title.textContent = topicLabel;
    document.title = topicLabel + " · SDSC5001";
    const topicPath = "./assets/slides/topic-" + deck;
    const slidePath = topicPath + "/" + page + ".webp";
    slideError.hidden = true;
    slide.alt = topicLabel + ", slide " + page + ". Select to open full size.";
    slide.src = slidePath;
    frame.href = slidePath;
    pdfLink.href = topicPath + ".pdf#page=" + page;
    pptLink.href = topicPath + ".pptx";
    pageInput.max = String(counts.get(deck));
    pageInput.value = String(page);
    status.textContent = "of " + counts.get(deck);
    previous.disabled = page === 1;
    next.disabled = page === counts.get(deck);
  }

  function goTo(candidate, newDeck = deck) {
    deck = newDeck;
    if (!validPage(candidate)) return;
    page = candidate;
    showSlide();
    const url = new URL(window.location.href);
    url.searchParams.set("topic", String(deck));
    url.searchParams.set("page", String(page));
    // A new lecture is a history entry; turning pages updates its permalink.
    if (new URLSearchParams(window.location.search).get("topic") === String(deck)) {
      history.replaceState(null, "", url);
    } else {
      history.pushState(null, "", url);
    }
  }

  select.addEventListener("change", () => goTo(1, Number(select.value)));
  previous.addEventListener("click", () => goTo(page - 1));
  next.addEventListener("click", () => goTo(page + 1));
  document.querySelector("#jump").addEventListener("submit", event => {
    event.preventDefault();
    goTo(pageInput.valueAsNumber);
  });
  document.addEventListener("keydown", event => {
    if (event.altKey || event.ctrlKey || event.metaKey || event.shiftKey ||
        event.target.closest?.("input, select, button, textarea")) return;
    if (event.key === "ArrowRight") goTo(page + 1);
    if (event.key === "ArrowLeft") goTo(page - 1);
  });
  slide.addEventListener("error", () => { slideError.hidden = false; });
  window.addEventListener("popstate", applyLocation);
  applyLocation();
})();
