/**
 * Interactive self-assessment form logic for CareerAI.
 */
document.addEventListener("DOMContentLoaded", () => {
  const form = document.getElementById("assessment-form");
  const errorBox = document.getElementById("assessment-error");
  const subjectsCount = document.getElementById("subjects-count");
  const submitBtn = document.getElementById("submit-assessment-btn");
  if (!form) return;

  const btnLabel = submitBtn.querySelector(".btn-label");
  const btnSpinner = submitBtn.querySelector(".btn-spinner");

  const updateSubjectsCount = () => {
    const selected = form.querySelectorAll('input[name="subjects"]:checked').length;
    subjectsCount.textContent = `${selected} selected`;
  };

  form.addEventListener("change", (event) => {
    if (event.target.name === "subjects") {
      updateSubjectsCount();
    }
  });
  updateSubjectsCount();

  const showError = (msg) => {
    errorBox.textContent = msg;
    errorBox.hidden = false;
    errorBox.scrollIntoView({ behavior: "smooth", block: "center" });
  };

  const clearError = () => {
    errorBox.textContent = "";
    errorBox.hidden = true;
  };

  const setLoading = (loading) => {
    submitBtn.disabled = loading;
    btnSpinner.hidden = !loading;
    btnLabel.textContent = loading ? "Matching careers…" : "See my top 3 matches";
  };

  form.addEventListener("submit", async (event) => {
    event.preventDefault();
    clearError();

    const eduInput = form.querySelector('input[name="education_level"]:checked');
    if (!eduInput) {
      showError("Please choose your current education level before continuing.");
      return;
    }

    const subjects = Array.from(form.querySelectorAll('input[name="subjects"]:checked')).map(
      (input) => input.value
    );
    if (subjects.length === 0) {
      showError("Please select at least one favourite subject.");
      return;
    }

    const ratings = {};
    const traitInputs = form.querySelectorAll("input[data-trait-key]:checked");
    traitInputs.forEach((input) => {
      ratings[input.dataset.traitKey] = Number(input.value);
    });

    if (Object.keys(ratings).length < 10) {
      showError("Please rate all 10 strengths from 1 to 5.");
      return;
    }

    setLoading(true);
    try {
      const response = await fetch("/api/assessment", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          education_level: eduInput.value,
          subjects,
          ratings,
        }),
      });
      const data = await response.json().catch(() => ({}));
      if (!response.ok || !data.ok) {
        showError(data.error || "Could not save your assessment. Please try again.");
        setLoading(false);
        return;
      }
      window.location.href = data.redirect || "/results";
    } catch {
      showError("Connection lost while submitting your assessment. Please check your server and try again.");
      setLoading(false);
    }
  });
});
