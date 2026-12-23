(function () {
  var elDados = document.getElementById("dados-grafo-vinculos");
  var cont = document.getElementById("grafo-vinculos");
  if (!elDados || !cont || typeof cytoscape === "undefined") return;
  var dados = JSON.parse(elDados.textContent);
  var elementos = [];
  dados.nos.forEach(function (n) {
    elementos.push({ data: { id: String(n.id), label: n.protocolo, cor: n.cor, url: n.url } });
  });
  dados.arestas.forEach(function (a, idx) {
    elementos.push({ data: { id: "e" + idx, source: a.origem, target: a.destino, label: a.label } });
  });
  var cy = cytoscape({
    container: cont,
    elements: elementos,
    style: [
      { selector: "node", style: { "background-color": "data(cor)", label: "data(label)", "font-size": "11px", color: "#111" } },
      { selector: "edge", style: { label: "data(label)", "font-size": "9px", "line-color": "#999", width: 2 } }
    ],
    layout: { name: "breadthfirst" }
  });
  cy.on("tap", "node", function (evt) {
    var url = evt.target.data("url");
    if (url) window.location.href = url;
  });
})();
