/* layout.js: menú según el rol y control de acceso a las páginas.
   La autorización efectiva la aplica el backend; ocultar enlaces no es una medida de seguridad. */

async function usuarioActual() {
  if (!sesion.access) return null;
  const guardado = sessionStorage.getItem("yo"); // una consulta por sesión
  if (guardado) return JSON.parse(guardado);
  const r = await api("/api/auth/yo/");
  if (!r.ok) return null;
  sessionStorage.setItem("yo", JSON.stringify(r.data));
  return r.data;
}

function dibujarMenu(yo) {
  const enlace = (href, texto, clase = "") => `<a class="${clase}" href="${href}">${texto}</a>`;
  let html = "";
  if (!yo) {
    html = enlace("login.html", "Iniciar sesión") + enlace("registro.html", "Hazte socio", "boton");
  } else {
    if (yo.es_personal) {
      html = enlace("recepcion.html", "Recepción") + enlace("dashboard.html", "Aforo") +
        enlace("clases.html", "Clases") + enlace("gestion.html", "Gestión");
    } else if (yo.es_socio) {
      html = enlace("panel.html", "Mi panel") + enlace("clases.html", "Clases");
    }
    html += `<button type="button" class="enlace" id="reglamento">Reglamento</button>
      <button type="button" class="salir" id="salir">Salir (${esc(yo.nombre)})</button>`;
  }
  $("#menu").innerHTML = html;
  $("#salir")?.addEventListener("click", cerrarSesion);
  $("#reglamento")?.addEventListener("click", descargarReglamento);
}

async function cerrarSesion() {
  // Anula el token de refresco y elimina los tokens del navegador.
  await api("/api/auth/logout/", { method: "POST", body: { refresh: sesion.refresh }, auth: false });
  sesion.borrar();
  location.href = "index.html";
}

async function descargarReglamento() {
  // El documento es privado en S3; la API entrega una URL temporal.
  const r = await api("/api/documentos/reglamento/");
  if (r.ok) location.assign(r.data.url);
  else alert(errorTexto(r));
}

// Página principal de cada rol.
const paginaInicial = (yo) => (yo?.es_personal ? "recepcion.html" : yo?.es_socio ? "panel.html" : "index.html");

/* Ingreso y registro: con una sesión iniciada se redirige a la página principal del rol. */
async function soloVisitantes() {
  const yo = await iniciarPagina("publico");
  if (yo) location.replace(paginaInicial(yo));
}

/* rol: "publico", "sesion", "socio" o "personal". Devuelve el usuario, o false si no tiene acceso. */
async function iniciarPagina(rol = "publico") {
  const yo = await usuarioActual();
  dibujarMenu(yo);
  if (rol === "publico") return yo;
  if (!yo) {
    irALogin();
    return false;
  }
  if ((rol === "personal" && !yo.es_personal) || (rol === "socio" && !yo.es_socio)) {
    $("main").innerHTML = `<h1>No tienes permiso para ver esta página</h1>
      <p>Tu cuenta no tiene permisos. <a href="index.html">Volver al inicio</a></p>`;
    return false;
  }
  return yo;
}
