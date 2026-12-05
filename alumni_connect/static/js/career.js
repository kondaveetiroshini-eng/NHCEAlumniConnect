// Updates the "Your career path" card on My profile when a career-related field changes (before saving).
(function () {
  const card = document.getElementById("career-card");
  const form = document.querySelector("form.work-form");
  if (!card || !form) return;
  const watched = ["department_id", "skills", "graduation_year", "cgpa", "internships", "projects", "certifications"];

  form.addEventListener("change", async (event) => {
    if (!watched.includes(event.target.name)) return;
    card.setAttribute("aria-busy", "true");
    try {
      const response = await fetch(card.dataset.previewUrl, { method: "POST", body: new FormData(form) });
      if (response.ok) card.innerHTML = await response.text();
    } catch (error) {
      // Leave the last result in place; the server-rendered card still updates after saving.
    } finally {
      card.removeAttribute("aria-busy");
    }
  });
})();
