/**
 * Loads Gemini explanations asynchronously on the Results page so Python
 * career matches, percentages, skills, and roadmaps are usable immediately.
 */
document.addEventListener("DOMContentLoaded", () => {
  const container = document.getElementById("matches-container");
  if (!container) return;

  const overviewBox = document.getElementById("ai-overview-box");
  const overviewText = document.getElementById("ai-overview-text");
  const statusText = document.getElementById("ai-status-text");
  const errorBanner = document.getElementById("ai-error-banner");
  const errorTitle = document.getElementById("ai-error-title");
  const errorMessage = document.getElementById("ai-error-message");
  const retryErrorBtn = document.getElementById("retry-error-btn");
  const retryAiBtn = document.getElementById("retry-ai-btn");

  const showError = (title, message) => {
    if (overviewBox) overviewBox.hidden = true;
    errorTitle.textContent = title || "AI explanation unavailable";
    errorMessage.textContent = message || "Your Python match results and roadmaps are still ready below.";
    errorBanner.hidden = false;
  };

  const applyExplanations = (data) => {
    errorBanner.hidden = true;
    if (overviewBox) {
      overviewBox.hidden = false;
      overviewBox.classList.remove("ai-loading-box");
    }
    if (overviewText && data.overview) {
      overviewText.textContent = data.overview;
      overviewText.classList.remove("muted-text");
    }
    if (statusText) {
      statusText.textContent = data.model ? `Explained by ${data.model}` : "Explained by Gemini";
    }

    const explanations = data.explanations || {};
    Object.entries(explanations).forEach(([careerId, text]) => {
      const target = document.getElementById(`explanation-${careerId}`);
      const pill = document.getElementById(`source-pill-${careerId}`);
      if (target && text) {
        target.textContent = text;
      }
      if (pill && text) {
        pill.textContent = "Gemini explanation";
        pill.classList.add("is-ai");
      }
    });
  };

  const fetchExplanations = async (force = false) => {
    errorBanner.hidden = true;
    if (overviewBox) {
      overviewBox.hidden = false;
      overviewBox.classList.add("ai-loading-box");
    }
    if (statusText) {
      statusText.textContent = "Generating personalized explanations with Gemini…";
    }

    try {
      const response = await fetch("/api/results/explain", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ force }),
      });
      const data = await response.json().catch(() => ({}));
      if (!response.ok || !data.ok) {
        showError(
          data.title || "Could not load Gemini explanation",
          data.message || "Your Python match results remain available below."
        );
        return;
      }
      applyExplanations(data);
    } catch {
      showError(
        "Connection lost",
        "Could not reach the server to fetch Gemini explanations. Your Python match results still work offline."
      );
    }
  };

  if (retryErrorBtn) {
    retryErrorBtn.addEventListener("click", () => fetchExplanations(true));
  }
  if (retryAiBtn) {
    retryAiBtn.addEventListener("click", () => fetchExplanations(true));
  }

  const hasCached = container.dataset.hasCached === "true";
  if (!hasCached) {
    fetchExplanations(false);
  }
});
