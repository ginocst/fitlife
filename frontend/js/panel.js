/* Panel del socio: membresía, código QR, reservas y accesos. */
function dibujarMembresia(m) {
  if (!m) return "<p>Aún no tienes una membresía. Paga tu plan en recepción para activarla.</p>";
  const estado = m.estado_actual;
  let detalle;
  if (estado === "ACTIVA") {
    detalle = `<div class="dias">${m.dias_restantes}</div>
      <p class="suave">días restantes (hasta el ${fecha(m.fecha_fin)})</p>`;
  } else if (estado === "CONGELADA") {
    detalle = `<p>Congelada desde el ${fecha(m.congelada_desde)}. Los días congelados se te devuelven al reactivarla.</p>`;
  } else {
    detalle = `<p>Venció el ${fecha(m.fecha_fin)}. Renueva tu plan en recepción.</p>`;
  }
  return `<p><span class="etiqueta ${estado}">${estado}</span> Plan ${esc(m.plan_nombre)}</p>${detalle}`;
}

void (async () => {
  if (!(await iniciarPagina("socio"))) return;
  const r = await api("/api/mi-panel/");
  if (!r.ok) return aviso(errorTexto(r), false);
  const d = r.data;
  $("#saludo").textContent = `Hola, ${d.nombre}`;
  $("#membresia").innerHTML = dibujarMembresia(d.membresia);
  $("#codigo").textContent = d.codigo_qr;

  // El QR requiere autenticación: se descarga con fetch y se muestra desde memoria.
  const qr = await api("/api/mi-qr/", { comoTexto: true });
  if (qr.ok) $("#qr").src = URL.createObjectURL(new Blob([qr.data], { type: "image/svg+xml" }));

  $("#reservas").innerHTML = d.reservas.length
    ? "<tr><th>Clase</th><th>Fecha</th><th>Estado</th></tr>" + d.reservas.map((x) => `<tr>
        <td>${esc(x.clase)}</td><td>${fechaHora(x.inicio)}</td>
        <td><span class="etiqueta ${x.estado}">${x.estado === "CONFIRMADA" ? "Confirmada" : "En espera"}</span>
        ${x.posicion_espera ? `(lugar ${x.posicion_espera})` : ""}</td></tr>`).join("")
    : '<tr><td class="suave">No tienes reservas.</td></tr>';

  $("#accesos").innerHTML = d.accesos.length
    ? "<tr><th>Fecha</th><th>Movimiento</th><th>Resultado</th></tr>" + d.accesos.map((a) => `<tr>
        <td>${fechaHora(a.fecha_hora)}</td><td>${a.tipo === "ENTRADA" ? "Entrada" : "Salida"}</td>
        <td><span class="etiqueta ${a.resultado}">${a.resultado === "PERMITIDO" ? "Permitido" : "Denegado"}</span>
        ${esc(a.motivo)}</td></tr>`).join("")
    : '<tr><td class="suave">Todavía no registras visitas.</td></tr>';
})();
