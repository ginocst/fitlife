/* Gestión (personal): CRUD de planes y clases, y registro de pagos. */
let permisos = new Set();
const datos = { planes: new Map(), clases: new Map() };
const puede = (permiso) => permisos.has(permiso);

async function enviar(method, ruta, body = null) {
  const r = await api(ruta, { method, body });
  aviso(r.ok ? "Cambio guardado en la base de datos." : errorTexto(r), r.ok);
  return r;
}

const boton = (accion, id, texto) =>
  `<button type="button" class="boton secundario chico" data-accion="${accion}" data-id="${id}">${texto}</button>`;

async function cargarPlanes() {
  const r = await api("/api/planes/");
  if (!r.ok) return aviso(errorTexto(r), false);
  datos.planes = new Map(r.data.map((p) => [String(p.id), p]));
  $("#tabla-planes").innerHTML =
    "<tr><th>ID</th><th>Nombre</th><th>Precio</th><th>Días</th><th>Activo</th><th></th></tr>" +
    r.data.map((p) => `<tr><td>${p.id}</td><td>${esc(p.nombre)}</td><td>${pesos(p.precio)}</td>
      <td>${p.duracion_dias}</td><td>${p.activo ? "Sí" : "No"}</td><td class="acciones">
      ${puede("membresias.change_plan") ? boton("editar-plan", p.id, "Editar") + boton("activar-plan", p.id, p.activo ? "Desactivar" : "Activar") : ""}
      ${puede("membresias.delete_plan") ? boton("borrar-plan", p.id, "Eliminar") : ""}</td></tr>`).join("");
  $("#pago-plan").innerHTML = r.data.filter((p) => p.activo)
    .map((p) => `<option value="${p.id}">${esc(p.nombre)} (${pesos(p.precio)})</option>`).join("");
}

async function cargarClases() {
  const r = await api("/api/clases/?proximas=1");
  if (!r.ok) return aviso(errorTexto(r), false);
  datos.clases = new Map(r.data.map((c) => [String(c.id), c]));
  $("#tabla-clases").innerHTML =
    "<tr><th>ID</th><th>Clase</th><th>Inicio</th><th>Instructor</th><th>Inscritos</th><th></th></tr>" +
    r.data.map((c) => `<tr><td>${c.id}</td><td>${esc(c.nombre)}</td><td>${fechaHora(c.inicio)}</td>
      <td>${esc(c.instructor)}</td><td>${c.confirmadas}/${c.cupo}</td><td class="acciones">
      ${puede("clases.change_clase") ? boton("editar-clase", c.id, "Editar") : ""}
      ${puede("clases.delete_clase") ? boton("borrar-clase", c.id, "Eliminar") : ""}</td></tr>`).join("");
}

async function cargarSocios() {
  const r = await api("/api/socios/");
  if (r.ok) $("#pago-socio").innerHTML = r.data
    .map((s) => `<option value="${s.id}">${esc(s.nombre)} (${esc(s.rut)})</option>`).join("");
}

async function cargarPagos() {
  const r = await api("/api/pagos/");
  if (!r.ok) return;
  $("#tabla-pagos").innerHTML =
    "<tr><th>ID</th><th>Socio</th><th>Plan</th><th>Monto</th><th>Membresía vence</th><th></th></tr>" +
    r.data.slice(0, 8).map((p) => `<tr><td>${p.id}</td><td>${esc(p.socio_nombre)}</td><td>${esc(p.plan_nombre)}</td>
      <td>${pesos(p.monto)}</td><td>${fecha(p.membresia_vence) || "-"}</td><td>
      ${puede("membresias.delete_pago") ? boton("borrar-pago", p.id, "Anular") : ""}</td></tr>`).join("");
}

/* Formularios de planes y clases: crean (POST) sin ID y reemplazan (PUT) con ID. */
function prepararFormulario({ id, ruta, permisoCrear, convertir, recargar }) {
  const form = $(id);
  form.dataset.editando = "";
  form.hidden = !puede(permisoCrear);
  form.addEventListener("submit", async (e) => {
    e.preventDefault();
    const cuerpo = convertir(Object.fromEntries(new FormData(form)));
    const editando = form.dataset.editando;
    const r = editando
      ? await enviar("PUT", `${ruta}${editando}/`, cuerpo)
      : await enviar("POST", ruta, cuerpo);
    if (!r.ok) return;
    form.reset();
    recargar();
  });
  form.addEventListener("reset", () => {
    form.dataset.editando = "";
    form.hidden = !puede(permisoCrear);
    form.querySelector("[type=submit]").textContent = "Crear";
  });
}

function editar(idFormulario, registro, valores) {
  const form = $(idFormulario);
  form.reset();
  form.hidden = false;
  form.dataset.editando = registro.id;
  for (const [campo, valor] of Object.entries(valores)) {
    const control = form.elements[campo];
    if (control.type === "checkbox") control.checked = valor;
    else control.value = valor;
  }
  form.querySelector("[type=submit]").textContent = `Guardar cambios (ID ${registro.id})`;
  form.scrollIntoView({ behavior: "smooth", block: "center" });
}

const ACCIONES = {
  "editar-plan": (id) => {
    const p = datos.planes.get(id);
    editar("#form-plan", p, { nombre: p.nombre, descripcion: p.descripcion, precio: p.precio, duracion_dias: p.duracion_dias, activo: p.activo });
  },
  "activar-plan": async (id) => {
    await enviar("PATCH", `/api/planes/${id}/`, { activo: !datos.planes.get(id).activo });
    void cargarPlanes();
  },
  "borrar-plan": async (id) => {
    if (!confirm("¿Eliminar este plan?")) return;
    await enviar("DELETE", `/api/planes/${id}/`);
    void cargarPlanes();
  },
  "editar-clase": (id) => {
    const c = datos.clases.get(id);
    editar("#form-clase", c, { nombre: c.nombre, instructor: c.instructor, sala: c.sala, inicio: c.inicio.slice(0, 16), duracion_min: c.duracion_min, cupo: c.cupo });
  },
  "borrar-clase": async (id) => {
    if (!confirm("¿Eliminar esta clase y sus reservas?")) return;
    await enviar("DELETE", `/api/clases/${id}/`);
    void cargarClases();
  },
  "borrar-pago": async (id) => {
    if (!confirm("¿Anular este pago? Se descuentan sus días de la membresía.")) return;
    await enviar("DELETE", `/api/pagos/${id}/`);
    void cargarPagos();
  },
};

$("main").addEventListener("click", (e) => {
  const b = e.target.closest("[data-accion]");
  if (b) ACCIONES[b.dataset.accion](b.dataset.id);
});

void (async () => {
  const yo = await iniciarPagina("personal");
  if (!yo) return;
  permisos = new Set(yo.permisos);

  prepararFormulario({
    id: "#form-plan", ruta: "/api/planes/", permisoCrear: "membresias.add_plan", recargar: cargarPlanes,
    convertir: (f) => ({ nombre: f.nombre, descripcion: f.descripcion, precio: Number(f.precio), duracion_dias: Number(f.duracion_dias), activo: f.activo === "on" }),
  });
  prepararFormulario({
    id: "#form-clase", ruta: "/api/clases/", permisoCrear: "clases.add_clase", recargar: cargarClases,
    convertir: (f) => ({ ...f, duracion_min: Number(f.duracion_min), cupo: Number(f.cupo) }),
  });
  $("#form-pago").hidden = !puede("membresias.add_pago");
  $("#form-pago").addEventListener("submit", async (e) => {
    e.preventDefault();
    const f = Object.fromEntries(new FormData(e.target));
    const r = await enviar("POST", "/api/pagos/", { socio: Number(f.socio), plan: Number(f.plan), medio: f.medio });
    if (r.ok) void cargarPagos();
  });

  await cargarPlanes();
  await cargarClases();
  await cargarSocios();
  await cargarPagos();
})();
