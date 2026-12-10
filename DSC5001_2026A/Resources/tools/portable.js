(() => {
  "use strict";
  const localFile = location.protocol === "file:";
  const standalone = document.body.hasAttribute("data-standalone");
  if (!localFile && !standalone) return;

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

  function usePublishedResources() {
    for (const link of document.querySelectorAll('a[href^="./"], a[href^="../Lecture/"]')) {
      const path = link.getAttribute("href")
        .replace(/^\.\/(?:Resources\/)?/, "")
        .replace(/^(?:\.\.\/)?Lecture\//, "assets/slides/");
      link.href = new URL(path, publicRoot);
    }
  }

  if (!localFile) {
    usePublishedResources();
    return;
  }

  // Use local resources when the HTML is opened from the full repository.
  const probe = new Image();
  probe.onerror = () => {
    note.hidden = false;
    usePublishedResources();
  };
  probe.src = standalone ? "./Lecture/topic-1/1.webp" : "../Lecture/topic-1/1.webp";
})();
