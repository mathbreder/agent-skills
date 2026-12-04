"use strict";
(() => {
  const filters = document.getElementById("filters");
  if (!filters) return;
  const search = document.getElementById("search");
  const category = document.getElementById("category");
  const client = document.getElementById("client");
  const cards = [...document.querySelectorAll("[data-plugin]")];
  const normalize = value => value.normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase();
  function update() {
    const query = normalize(search.value.trim()).split(/\s+/).filter(Boolean);
    let count = 0;
    for (const card of cards) {
      const text = normalize(card.dataset.search);
      const match = query.every(word => text.includes(word)) &&
        (!category.value || card.dataset.category === category.value) &&
        (!client.value || card.dataset.clients.split(" ").includes(client.value));
      card.hidden = !match;
      if (match) count++;
    }
    document.getElementById("results").textContent = count + " plugin(s)";
    document.getElementById("empty").hidden = count !== 0;
  }
  search.addEventListener("input", update);
  category.addEventListener("change", update);
  client.addEventListener("change", update);
  document.getElementById("reset").addEventListener("click", () => {
    search.value = category.value = client.value = "";
    update();
    search.focus();
  });
  filters.hidden = false;
  update();
})();
