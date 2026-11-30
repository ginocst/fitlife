/* Recepción: validación de códigos QR en el control de acceso. */
async function validar(codigo) {
  if (!codigo) return;
  const r = await api("/api/accesos/validar/", { method: "POST", body: { codigo } });
  if (!r.ok) {
    $("#veredicto").className = "veredicto DENEGADO";
    $("#veredicto").innerHTML = `<h2>Error</h2><p>${esc(errorTexto(r))}</p>`;
    return;
  }
  const a = r.data;
  const titulo = a.resultado === "DENEGADO" ? "Acceso denegado" : a.tipo === "SALIDA" ? "Salida" : "Adelante";
  $("#veredicto").className = "veredicto " + a.resultado;
  $("#veredicto").innerHTML = `<h2>${titulo}</h2>
    <p><strong>${esc(a.socio_nombre || "Código desconocido")}</strong></p>
    <p>${esc(a.motivo)}</p><p class="ms">Validado en ${a.tiempo_ms} ms</p>`;
  void cargarHistorial();
}

async function cargarHistorial() {
  const r = await api("/api/accesos/");
  if (!r.ok || !r.data.length) return;
  $("#historial").innerHTML = "<tr><th>Hora</th><th>Socio</th><th>Movimiento</th><th>Resultado</th></tr>" +
    r.data.slice(0, 10).map((a) => `<tr><td>${hora(a.fecha_hora)}</td><td>${esc(a.socio_nombre || a.codigo)}</td>
      <td>${a.tipo === "ENTRADA" ? "Entrada" : "Salida"}</td>
      <td><span class="etiqueta ${a.resultado}">${a.resultado === "PERMITIDO" ? "Permitido" : "Denegado"}</span>
      ${esc(a.motivo)}</td></tr>`).join("");
}

async function cargarSimulador() {
  const r = await api("/api/socios/");
  if (!r.ok) return;
  const ESTADOS = { ACTIVA: "activa", VENCIDA: "vencida", CONGELADA: "congelada", SIN_MEMBRESIA: "sin membresía" };
  $("#simulador").insertAdjacentHTML("beforeend", r.data.map((s) =>
    `<option value="${esc(s.codigo_qr)}">${esc(s.nombre)} (${ESTADOS[s.estado_membresia]})</option>`).join(""));
}

$("#form-lector").addEventListener("submit", (e) => {
  e.preventDefault();
  void validar($("#codigo").value.trim());
  $("#codigo").value = "";
  $("#codigo").focus(); // prepara la siguiente lectura
});
$("#simulador").addEventListener("change", (e) => {
  void validar(e.target.value);
  e.target.value = "";
  $("#codigo").focus();
});

void (async () => {
  if (!(await iniciarPagina("personal"))) return;
  await cargarHistorial();
  await cargarSimulador();
})();
