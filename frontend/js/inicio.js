/* Portada: planes y ocupación del gimnasio, ambos de acceso público. */
async function cargarPlanes() {
  const r = await api("/api/planes/", { auth: false });
  $("#planes").innerHTML = !r.ok
    ? `<p class="suave">${esc(errorTexto(r))}</p>`
    : r.data.map((p) => `<article class="tarjeta plan">
        <h3>${esc(p.nombre)}</h3>
        <div class="precio">${pesos(p.precio)}</div>
        <p class="suave">${p.duracion_dias} día${p.duracion_dias === 1 ? "" : "s"} de acceso. ${esc(p.descripcion)}</p>
      </article>`).join("") || '<p class="suave">Pronto publicaremos nuestros planes.</p>';
}

async function actualizarAforo() {
  const r = await api("/api/aforo/", { auth: false });
  if (!r.ok) return;
  const p = r.data.porcentaje;
  const nivel = p >= 90 ? "alto" : p >= 70 ? "medio" : "bajo";
  $("#porcentaje").textContent = p;
  $("#barra").style.width = Math.min(p, 100) + "%";
  $("#barra").className = nivel;
  $("#texto-aforo").textContent = {
    bajo: "Tranquilo: buen momento para venir.",
    medio: "Moderado: algunas máquinas ocupadas.",
    alto: "Muy lleno: considera venir más tarde.",
  }[nivel];
}

void (async () => {
  const yo = await iniciarPagina("publico");
  $("#invitacion").hidden = Boolean(yo); // solo para visitantes sin sesión
  await cargarPlanes();
  await actualizarAforo();
  setInterval(actualizarAforo, 15000);
})();
