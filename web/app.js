const fallbackData = {
  sources: ["sample"],
  season_rows: [
    {
      source: "sample",
      source_player_id_type: "sample",
      season: 2024,
      pitcher_id: "demo001",
      pitcher_name: "Official Reliever",
      official_wins: 10,
      new_wins: 4,
      most_outs_new_wins: 4,
      wins_delta: -6,
      most_outs_wins_delta: -6,
      games_pitched: 62,
      bbref_id: "",
    },
    {
      source: "sample",
      source_player_id_type: "sample",
      season: 2024,
      pitcher_id: "demo002",
      pitcher_name: "Six Inning Starter",
      official_wins: 8,
      new_wins: 15,
      most_outs_new_wins: 15,
      wins_delta: 7,
      most_outs_wins_delta: 7,
      games_pitched: 29,
      bbref_id: "",
    },
  ],
  career_rows: [
    {
      source: "sample",
      source_player_id_type: "sample",
      season: "Career",
      pitcher_id: "demo002",
      pitcher_name: "Six Inning Starter",
      official_wins: 8,
      new_wins: 15,
      most_outs_new_wins: 15,
      wins_delta: 7,
      most_outs_wins_delta: 7,
      games_pitched: 29,
      seasons: 1,
      bbref_id: "",
    },
    {
      source: "sample",
      source_player_id_type: "sample",
      season: "Career",
      pitcher_id: "demo001",
      pitcher_name: "Official Reliever",
      official_wins: 10,
      new_wins: 4,
      most_outs_new_wins: 4,
      wins_delta: -6,
      most_outs_wins_delta: -6,
      games_pitched: 62,
      seasons: 1,
      bbref_id: "",
    },
  ],
  coverage: [
    {
      source: "sample",
      season: 2024,
      games: 100,
      official_winner_missing: 0,
      official_winner_in_pitcher_lines: 100,
      tie_games: 3,
    },
  ],
};

let data = fallbackData;
let activeRule = "qualified";
let activeScope = "career";
let sortField = "new_wins";
let sortDirection = -1;

const ruleFilter = document.querySelector("#ruleFilter");
const scopeFilter = document.querySelector("#scopeFilter");
const seasonFilter = document.querySelector("#seasonFilter");
const minGamesFilter = document.querySelector("#minGamesFilter");
const searchBox = document.querySelector("#searchBox");
const leaderboardBody = document.querySelector("#leaderboardTable tbody");
const coverageBody = document.querySelector("#coverageTable tbody");
const methodBlurb = document.querySelector("#methodBlurb");

async function init() {
  try {
    const response = await fetch("data/results.json", { cache: "no-store" });
    if (response.ok) data = await response.json();
  } catch (error) {
    data = fallbackData;
  }

  populateFilters();
  bindEvents();
  render();
}

function populateFilters() {
  const seasons = ["All", ...new Set(data.season_rows.map((row) => row.season).sort((a, b) => b - a))];
  seasonFilter.innerHTML = seasons
    .map((value) => {
      const label = escapeHtml(String(value));
      return `<option value="${label}">${label}</option>`;
    })
    .join("");
}

function bindEvents() {
  ruleFilter.addEventListener("change", () => {
    activeRule = ruleFilter.value;
    render();
  });
  scopeFilter.addEventListener("change", () => {
    activeScope = scopeFilter.value;
    render();
  });
  seasonFilter.addEventListener("change", () => {
    if (seasonFilter.value !== "All" && activeScope !== "season") {
      activeScope = "season";
      scopeFilter.value = activeScope;
    }
    render();
  });
  minGamesFilter.addEventListener("input", render);
  searchBox.addEventListener("input", render);

  document.querySelectorAll("#leaderboardTable th[data-sort]").forEach((header) => {
    header.addEventListener("click", () => {
      const field = header.dataset.sort;
      sortDirection = sortField === field ? sortDirection * -1 : -1;
      sortField = field;
      render();
    });
  });
}

function filteredRows() {
  const rows = currentScopeRows();
  const season = seasonFilter.value;
  const minGames = Number(minGamesFilter.value || 0);
  const search = searchBox.value.trim().toLowerCase();
  return rows.filter((row) => {
    if (activeScope === "season" && season !== "All" && String(row.season) !== season) return false;
    if (Number(row.games_pitched || 0) < minGames) return false;
    if (search) {
      const haystack = `${row.pitcher_name || ""} ${row.pitcher_id || ""}`.toLowerCase();
      if (!haystack.includes(search)) return false;
    }
    return true;
  });
}

function render() {
  const rows = filteredRows();
  renderMethodBlurb();
  renderLeaderboard(rows);
  renderCoverage();
}

function renderMethodBlurb() {
  const seasons = [...new Set(data.season_rows.map((row) => Number(row.season)).filter(Boolean))].sort((a, b) => a - b);
  const method = activeRule === "qualified"
    ? "Wins re-assigned to the winning-team pitcher with the most outs recorded, provided he recorded at least 5 innings; tied leaders go to whoever appeared earliest."
    : "Wins re-assigned to the winning-team pitcher with the most outs recorded, with no innings minimum; tied leaders go to whoever appeared earliest.";
  if (!seasons.length) {
    methodBlurb.textContent = `${method} Built from completed-season Retrosheet data.`;
    return;
  }
  methodBlurb.textContent = `${method} Built from completed-season Retrosheet data; dataset covers ${seasons.length.toLocaleString()} seasons, ${seasons[0]}-${seasons[seasons.length - 1]}.`;
}

function renderLeaderboard(rows) {
  document.querySelectorAll("#leaderboardTable th[data-sort]").forEach((header) => {
    header.classList.toggle("sorted", header.dataset.sort === sortField);
    header.dataset.direction = header.dataset.sort === sortField
      ? (sortDirection === -1 ? "desc" : "asc")
      : "";
  });

  const sorted = rows
    .filter(rowPassesActiveBoard)
    .slice()
    .sort((a, b) => compareValues(sortValue(a, sortField), sortValue(b, sortField)) * sortDirection)
    .slice(0, 200);

  leaderboardBody.innerHTML = sorted
    .map((row) => {
      const newWins = metricValue(row, "new_wins");
      const officialWinRate = metricValue(row, "official_win_rate");
      const newWinRate = metricValue(row, "new_win_rate");
      const delta = Number(metricValue(row, "wins_delta") || 0);
      const deltaClass = delta > 0 ? "delta-pos" : delta < 0 ? "delta-neg" : "";
      const pitcherLabel = escapeHtml(row.pitcher_name || row.pitcher_id);
      const pitcherUrl = bbrefPlayerUrl(row);
      return `<tr>
        <td class="num ${sortedClass("season")}">${row.season}</td>
        <td class="${sortedClass("pitcher_name")}"><a class="player-link" href="${pitcherUrl}" target="_blank" rel="noopener noreferrer">${pitcherLabel}</a></td>
        <td class="num ${sortedClass("official_wins")}">${formatNumber(row.official_wins)}</td>
        <td class="num ${sortedClass("new_wins")}">${formatNewWins(newWins)}</td>
        <td class="num ${deltaClass} ${sortedClass("wins_delta")}">${formatSigned(delta)}</td>
        <td class="num ${sortedClass("official_win_rate")}">${formatRate(officialWinRate)}</td>
        <td class="num ${sortedClass("new_win_rate")}">${formatRate(newWinRate)}</td>
        <td class="num ${sortedClass("games_pitched")}">${formatNumber(row.games_pitched)}</td>
      </tr>`;
    })
    .join("");
}

function rowPassesActiveBoard(row) {
  const officialWins = Number(row.official_wins || 0);
  const newWins = Number(metricValue(row, "new_wins") || 0);
  return officialWins > 0 || newWins > 0;
}

function sortValue(row, field) {
  return metricValue(row, field);
}

function metricValue(row, field) {
  if (field === "official_win_rate") return winRate(row.official_wins, row.games_pitched);
  if (field === "new_win_rate") return winRate(metricValue(row, "new_wins"), row.games_pitched);
  if (activeRule === "mostOuts") {
    if (field === "new_wins") return row.most_outs_new_wins;
    if (field === "wins_delta") return row.most_outs_wins_delta;
  }
  return row[field];
}

function winRate(wins, games) {
  const gameCount = Number(games || 0);
  if (gameCount <= 0) return 0;
  return Number(wins || 0) / gameCount;
}

function sortedClass(field) {
  return field === sortField ? "sorted-cell" : "";
}

function bbrefPlayerUrl(row) {
  if (row.bbref_id) {
    const id = String(row.bbref_id);
    return `https://www.baseball-reference.com/players/${encodeURIComponent(id[0])}/${encodeURIComponent(id)}.shtml`;
  }
  return bbrefSearchUrl(row.pitcher_name || row.pitcher_id);
}

function bbrefSearchUrl(name) {
  return `https://www.baseball-reference.com/search/search.fcgi?search=${encodeURIComponent(name || "")}`;
}

function currentScopeRows() {
  if (activeScope === "career") return data.career_rows || [];
  return data.season_rows || [];
}

function renderCoverage() {
  const season = seasonFilter.value;
  const rows = data.coverage.filter((row) => {
    if (season !== "All" && String(row.season) !== season) return false;
    return true;
  }).sort((a, b) => Number(a.season) - Number(b.season));

  coverageBody.innerHTML = rows
    .map(
      (row) => `<tr>
        <td class="num">${row.season}</td>
        <td class="num">${formatNumber(row.games)}</td>
        <td class="num">${formatNumber(row.official_winner_in_pitcher_lines)}</td>
        <td class="num">${formatNumber(row.official_winner_missing)}</td>
        <td class="num">${formatNumber(row.tie_games)}</td>
      </tr>`
    )
    .join("");
}

function compareValues(a, b) {
  const aNum = Number(a);
  const bNum = Number(b);
  if (!Number.isNaN(aNum) && !Number.isNaN(bNum)) return aNum - bNum;
  return String(a || "").localeCompare(String(b || ""));
}

function sum(rows, field) {
  return rows.reduce((total, row) => total + Number(row[field] || 0), 0);
}

function formatNumber(value) {
  const num = Number(value || 0);
  return Number.isInteger(num) ? num.toLocaleString() : num.toFixed(1);
}

function formatSigned(value) {
  if (value > 0) return `+${formatNumber(value)}`;
  return formatNumber(value);
}

function formatNewWins(value) {
  return Number(value || 0).toLocaleString(undefined, {
    maximumFractionDigits: 0,
  });
}

function formatRate(value) {
  return Number(value || 0).toLocaleString(undefined, {
    minimumFractionDigits: 3,
    maximumFractionDigits: 3,
  });
}

function escapeHtml(value) {
  return String(value)
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;")
    .replace(/'/g, "&#039;");
}

init();
