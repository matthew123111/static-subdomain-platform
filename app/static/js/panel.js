document.addEventListener("DOMContentLoaded", () => {
  document.querySelectorAll("[data-slug-preview]").forEach((form) => {
    const input = form.querySelector('input[name="slug"]');
    const target = form.querySelector("[data-preview-target]");
    const sitesDomain = form.getAttribute("data-sites-domain");

    if (!input || !target || !sitesDomain) {
      return;
    }

    const updatePreview = () => {
      const slug = input.value.trim().toLowerCase();
      target.textContent = slug ? `${slug}.${sitesDomain}` : `your-name.${sitesDomain}`;
    };

    input.addEventListener("input", updatePreview);
    updatePreview();
  });

  document.querySelectorAll("form[data-confirm]").forEach((form) => {
    form.addEventListener("submit", (event) => {
      const message = form.getAttribute("data-confirm") || "Are you sure?";
      if (!window.confirm(message)) {
        event.preventDefault();
      }
    });
  });
});
