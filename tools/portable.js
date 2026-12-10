(() => {
  "use strict";
  if (location.protocol !== "file:") return;

  const dialog = document.querySelector("#notes-dialog");
  const notesFrame = document.querySelector("#offline-notes");
  const note = document.querySelector("#offline-message");
  const publicRoot = "https://wh1720184836-oss.github.io/sdsc5001-review/";

  function bytesFromTemplate(selector) {
    const data = document.querySelector(selector).content.textContent.trim();
    return Uint8Array.from(atob(data), char => char.charCodeAt(0));
  }

  for (const link of document.querySelectorAll("[data-offline-notes]")) {
    link.addEventListener("click", event => {
      event.preventDefault();
      if (!notesFrame.srcdoc) {
        notesFrame.srcdoc = new TextDecoder().decode(bytesFromTemplate("#review-data"));
      }
      dialog.showModal();
    });
  }

  let pdfUrl;
  for (const link of document.querySelectorAll("[data-offline-sheet]")) {
    link.addEventListener("click", event => {
      event.preventDefault();
      if (!pdfUrl) {
        pdfUrl = URL.createObjectURL(new Blob([bytesFromTemplate("#sheet-data")], { type: "application/pdf" }));
      }
      const open = document.createElement("a");
      open.href = pdfUrl;
      open.target = "_blank";
      open.rel = "noopener";
      if (link.hasAttribute("download")) open.download = "SDSC5001-Formula-Sheet.pdf";
      document.body.append(open);
      open.click();
      open.remove();
    });
  }

  // A full repository download has the slide files beside index.html.
  // A stand-alone copy uses public URLs for those additional files.
  const probe = new Image();
  probe.onerror = () => {
    note.hidden = false;
    for (const link of document.querySelectorAll('a[href^="./"]')) {
      link.href = new URL(link.getAttribute("href"), publicRoot);
    }
    const figure = document.querySelector(".project-card img");
    figure.src = new URL(figure.getAttribute("src"), publicRoot);
  };
  probe.src = "./assets/slides/topic-1/1.webp";
})();
