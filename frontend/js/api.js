/* api.js: comunicación con la API REST mediante JSON y JWT.

   - El token de acceso, de corta duración, se envía en la cabecera Authorization.
   - Al vencer, se renueva automáticamente con el token de refresco.
   - Los tokens se guardan en sessionStorage y se eliminan al cerrar la pestaña. */

const $ = (selector) => document.querySelector(selector);

// Escapa el texto antes de insertarlo como HTML para prevenir XSS.
const esc = (texto) =>
  String(texto ?? "").replace(
    /[&<>"']/g,
    (c) =>
      ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c],
  );

// Registra los errores asíncronos no controlados.
window.addEventListener("unhandledrejection", (e) => console.error("Error no controlado:", e.reason));

const API_URL = window.FITLIFE.API_URL.replace(/\/$/, "");
const ZONA = window.FITLIFE.ZONA_HORARIA;

const formato = (opciones) => new Intl.DateTimeFormat("es-CL", { timeZone: ZONA, ...opciones });
const hora = (iso) => formato({ hour: "2-digit", minute: "2-digit", hour12: false }).format(new Date(iso));
// Fechas en formato dd/mm/aa.
const fechaCorta = (iso) =>
  new Intl.DateTimeFormat("en-GB", { timeZone: ZONA, day: "2-digit", month: "2-digit", year: "2-digit" }).format(new Date(iso));
const dia = (iso) => `${formato({ weekday: "long" }).format(new Date(iso))} ${fechaCorta(iso)}`;
const fechaHora = (iso) => `${fechaCorta(iso)} ${hora(iso)}`;
// "2026-11-29" -> "29/11/26", sin usar Date para evitar cambios de día por zona horaria.
const fecha = (texto) => String(texto ?? "").split("-").reverse().map((parte) => parte.slice(-2)).join("/");
const pesos = (n) => "$" + Number(n).toLocaleString("es-CL");

const sesion = {
  get access() { return sessionStorage.getItem("access"); },
  get refresh() { return sessionStorage.getItem("refresh"); },
  guardar({ access, refresh }) {
    sessionStorage.setItem("access", access);
    if (refresh) sessionStorage.setItem("refresh", refresh);
  },
  borrar() { sessionStorage.clear(); },
};

const esperar = (ms) => new Promise((resolver) => setTimeout(resolver, ms));
let renovacion = null; // evita renovaciones simultáneas

function renovarToken() {
  if (!sesion.refresh) return Promise.resolve(false);
  renovacion ??= fetch(`${API_URL}/api/auth/token/refrescar/`, {
    method: "POST",
    headers: { "Content-Type": "application/json", Accept: "application/json" },
    body: JSON.stringify({ refresh: sesion.refresh }),
  })
    .then(async (res) => {
      if (!res.ok) return false;
      sesion.guardar(await res.json());
      return true;
    })
    .catch(() => false)
    .finally(() => { renovacion = null; });
  return renovacion;
}

function irALogin() {
  sesion.borrar();
  location.href = "login.html";
}

/* Realiza una petición a la API y devuelve { ok, status, data }. */
async function api(ruta, { method = "GET", body = null, auth = true, comoTexto = false } = {}) {
  let renovado = false;
  for (let intento = 0; ; intento++) {
    const headers = { Accept: comoTexto ? "*/*" : "application/json" };
    if (body) headers["Content-Type"] = "application/json";
    if (auth && sesion.access) headers.Authorization = `Bearer ${sesion.access}`;

    let res;
    try {
      res = await fetch(API_URL + ruta, { method, headers, body: body ? JSON.stringify(body) : null });
    } catch {
      return { ok: false, status: 0, data: { detail: "No se pudo conectar con la API." } };
    }

    // 429: límite superado. Las lecturas se reintentan tras una pausa.
    if (res.status === 429 && method === "GET" && intento < 3) {
      await esperar(700 * (intento + 1));
      continue;
    }
    // 401: token vencido o inválido. Se renueva una vez y se repite la petición.
    if (res.status === 401 && auth) {
      if (!renovado && (await renovarToken())) {
        renovado = true;
        continue;
      }
      irALogin();
      return { ok: false, status: 401, data: null };
    }

    let data;
    if (comoTexto && res.ok) data = await res.text();
    else data = await res.json().catch(() => null);
    return { ok: res.ok, status: res.status, data };
  }
}

/* Convierte un error de la API en un mensaje legible. */
function errorTexto(r) {
  if (r.status === 429) return "Demasiadas solicitudes. Espera unos segundos e inténtalo de nuevo.";
  const data = r.data;
  if (!data) return "Ocurrió un error. Intenta nuevamente.";
  if (data.detail) return data.detail;
  if (Array.isArray(data)) return data.join(" ");
  return Object.entries(data)
    .map(([campo, msg]) => (campo === "non_field_errors" ? "" : `${campo}: `) + [msg].flat().join(" "))
    .join(" | ");
}

function aviso(texto, ok) {
  const caja = $("#msg");
  caja.textContent = texto;
  caja.className = "aviso " + (ok ? "ok" : "error");
  caja.hidden = false;
}
