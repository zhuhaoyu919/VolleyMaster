(() => {
  const canvas = document.querySelector("[data-match-trend]");
  if (!canvas) {
    return;
  }

  const status = document.querySelector("[data-history-chart-status]");
  const readColor = (name, fallback) => (
    getComputedStyle(document.documentElement).getPropertyValue(name).trim() || fallback
  );

  const loadTrend = async () => {
    if (typeof Chart === "undefined") {
      status.textContent = "The chart library could not be loaded.";
      return;
    }

    try {
      const response = await fetch(canvas.dataset.trendEndpoint, {
        headers: { Accept: "application/json" },
      });
      if (!response.ok) {
        throw new Error("Trend request failed");
      }

      const trend = await response.json();
      const textColor = readColor("--color-text-muted", "#4c5e65");
      const subtleColor = readColor("--color-text-subtle", "#5d7077");
      const gridColor = readColor("--color-border", "#cbd6d9");
      const redColor = readColor("--color-team-red", "#b43b47");
      const blueColor = readColor("--color-team-blue", "#315fae");

      new Chart(canvas, {
        type: "line",
        data: {
          labels: trend.labels,
          datasets: [
            {
              label: canvas.dataset.teamAName,
              data: trend.team_a,
              borderColor: redColor,
              backgroundColor: redColor,
              pointRadius: trend.labels.length < 24 ? 2.5 : 0,
              pointHoverRadius: 5,
              borderWidth: 2.5,
              tension: 0.2,
            },
            {
              label: canvas.dataset.teamBName,
              data: trend.team_b,
              borderColor: blueColor,
              backgroundColor: blueColor,
              pointRadius: trend.labels.length < 24 ? 2.5 : 0,
              pointHoverRadius: 5,
              borderWidth: 2.5,
              tension: 0.2,
            },
          ],
        },
        options: {
          responsive: true,
          maintainAspectRatio: false,
          interaction: { intersect: false, mode: "index" },
          plugins: {
            legend: {
              position: "top",
              align: "end",
              labels: { color: textColor, usePointStyle: true, boxWidth: 8 },
            },
            tooltip: {
              backgroundColor: readColor("--color-surface-raised", "#ffffff"),
              titleColor: readColor("--color-text", "#17252b"),
              bodyColor: textColor,
              borderColor: gridColor,
              borderWidth: 1,
            },
          },
          scales: {
            x: {
              ticks: { color: subtleColor, maxTicksLimit: 12, maxRotation: 0 },
              grid: { color: gridColor },
            },
            y: {
              beginAtZero: true,
              ticks: { color: subtleColor, precision: 0 },
              grid: { color: gridColor },
            },
          },
        },
      });
      status.textContent = trend.labels.length > 1
        ? `${trend.labels.length - 1} recorded events`
        : "No scoring events recorded.";
    } catch (error) {
      status.textContent = "The score trend is unavailable.";
      console.error("Could not load match history trend.", error);
    }
  };

  loadTrend();
})();
