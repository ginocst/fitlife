/* Panel de aforo, actualizado mediante consultas periódicas. */
const COLORES = { bajo: "var(--ok)", medio: "var(--alerta)", alto: "var(--error)" };

async function refrescar() {
  const r = await api("/api/dashboard/");
  if (!r.ok) return;
  const d = r.data;
  $("#anillo").style.setProperty("--p", Math.min(d.porcentaje, 100));
  $("#anillo").style.setProperty("--color", COLORES[d.nivel]);
  $("#actual").textContent = d.aforo_actual;
  $("#maximo").textContent = d.aforo_maximo;
  $("#porcentaje").textContent = d.porcentaje + "% de ocupación";
  $("#entradas").textContent = d.entradas_hoy;
  $("#denegados").textContent = d.denegados_hoy;
  $("#ms").textContent = d.tiempo_promedio_ms;
  $("#activas").textContent = d.membresias.ACTIVA;
  $("#actualizado").textContent = d.actualizado;
  $("#clases").innerHTML = d.clases_hoy.length
    ? "<tr><th>Hora</th><th>Clase</th><th>Inscritos</th><th>En espera</th></tr>" + d.clases_hoy.map((c) =>
        `<tr><td>${esc(c.inicio)}</td><td>${esc(c.nombre)}</td><td>${c.confirmadas}/${c.cupo}</td><td>${c.en_espera}</td></tr>`).join("")
    : '<tr><td class="suave">No hay clases hoy.</td></tr>';
  $("#accesos").innerHTML = d.ultimos_accesos.length
    ? "<tr><th>Hora</th><th>Socio</th><th>Resultado</th></tr>" + d.ultimos_accesos.map((a) => `<tr><td>${esc(a.hora)}</td><td>${esc(a.socio)}</td>
        <td><span class="etiqueta ${a.resultado}">${a.tipo === "SALIDA" ? "Salida" : a.resultado === "PERMITIDO" ? "Entrada" : "Denegado"}</span>
        ${a.resultado === "DENEGADO" ? esc(a.motivo) : ""}</td></tr>`).join("")
    : '<tr><td class="suave">Sin movimientos hoy.</td></tr>';
  $("#dentro").textContent = d.dentro.length ? d.dentro.join(", ") : "Nadie por ahora.";
}

// Actualiza cada 5 segundos con la pestaña visible, para moderar el consumo de la API.
async function ciclo() {
  if (!document.hidden) await refrescar();
  setTimeout(ciclo, 5000);
}

void (async () => {
  if (await iniciarPagina("personal")) void ciclo();
})();
