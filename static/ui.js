(() => {
  const windowBody = document.getElementById("window-body");
  const toggle = document.getElementById("sidebar-toggle");

  function toggleSidebar() {
    windowBody.classList.toggle("collapsed");
  }

  toggle.addEventListener("click", toggleSidebar);

  // Cmd+B (Mac) or Ctrl+B, like most Mac apps
  document.addEventListener("keydown", (e) => {
    if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === "b") {
      e.preventDefault();
      toggleSidebar();
    }
  });
})();