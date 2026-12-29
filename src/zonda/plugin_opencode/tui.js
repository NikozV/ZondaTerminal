// El plugin de Zonda para OpenCode: anota en qué está la conversación de este panel, para los avisos y para retomarla.
//
// Corre en la parte de terminal de OpenCode, una por panel, y no en su servidor: el de OpenCode 2 es uno solo para todos
// los paneles. Por eso también llegan los avisos de los demás, y acá se miran solo los de la conversación a la vista y sus
// subagentes. Zonda lo carga con dos variables de entorno (zonda/opencode.py); no toca tu configuración.
//
// Vale para las dos versiones: OpenCode 1 llama a tui() y OpenCode 2 a setup().
import fs from "node:fs"
import path from "node:path"

const PANEL = process.env.ZONDA_PANE ?? ""
const DATOS = process.env.ZONDA_DATOS ?? ""

const QUIETOS = 1500 // milisegundos

function anotar(evento, sesion, mensaje) {
  try {
    const carpeta = path.join(DATOS, "eventos")
    fs.mkdirSync(carpeta, { recursive: true, mode: 0o700 })
    const archivo = path.join(carpeta, `${PANEL}.json`)
    const temporal = `${archivo}.${process.pid}.tmp`
    // pid: así Zonda sabe si lo anotó el que ve en la terminal o uno anterior
    const info = { agente: "opencode", evento, session_id: sesion, transcript: null, mensaje, tipo: null, pid: process.pid, t: Date.now() / 1000 }
    fs.rmSync(temporal, { force: true })
    fs.writeFileSync(temporal, JSON.stringify(info), { mode: 0o600, flag: "wx" })
    fs.renameSync(temporal, archivo) // de una vez: Zonda nunca lee uno a medias
  } catch {
    // un aviso que no sale no puede cortar a OpenCode
  }
}

// vista(): el id de la conversación a la vista, o undefined. padre(id): la que abrió a ese subagente.
// actual(id): lo que OpenCode ya sabe de ella al abrirla, { trabaja, pedidos: [[id, texto]] }.
// modelos(): los que cargó hasta ahora, como texto; vacío si ninguno.
function seguir({ vista, padre, actual, modelos }) {
  const trabajan = new Set()
  const pedidos = new Map() // lo que espera tu respuesta: id → { sesion, texto }
  let sesion, ultimo
  let lista = false
  let cargados = ""
  let desde = 0

  // ¿Ya se le puede enviar un mensaje? Al abrir pasa un momento sin modelos cargados: con uno enviado justo ahí (el de
  // --prompt), OpenCode 2 contestó con su modelo gratis, en internet, y no con el elegido en la configuración. Está lista
  // cuando ya hay modelos y dejan de cambiar por un rato.
  function mirarModelos() {
    if (lista) return
    const ahora = modelos()
    if (ahora !== cargados) {
      cargados = ahora
      desde = Date.now()
    }
    lista = cargados !== "" && Date.now() - desde >= QUIETOS
  }

  function raiz(id) {
    for (let n = 0; n < 20; n++) {
      const arriba = padre(id)
      if (!arriba || arriba === id) break
      id = arriba
    }
    return id
  }

  function mirar() {
    try {
      mirarModelos()
      const id = vista()
      if (!id) {
        if (lista && !sesion && !ultimo) anotar((ultimo = "SessionStart"), null, null)
        return
      }
      const de = raiz(id)
      if (de !== sesion) {
        sesion = de
        ultimo = undefined
        const ya = actual(de)
        if (ya.trabaja) trabajan.add(de)
        for (const [pedido, texto] of ya.pedidos) pedidos.set(pedido, { sesion: de, texto })
      }
      const pedido = [...pedidos.values()].find((p) => raiz(p.sesion) === sesion)
      const evento = pedido
        ? "Notification"
        : trabajan.has(sesion)
          ? "BeforeAgent"
          : ultimo && ultimo !== "SessionStart"
            ? "AfterAgent"
            : "SessionStart"
      const clave = pedido ? `${evento} ${pedido.texto}` : evento
      if (clave === ultimo || (clave === "SessionStart" && !lista)) return
      ultimo = clave
      anotar(evento, sesion, pedido?.texto ?? null)
    } catch {
      // lo mismo: nunca cortar a OpenCode
    }
  }

  const reloj = setInterval(mirar, 500) // cambiar de conversación no avisa
  mirar()
  return {
    empezo: (id) => (trabajan.add(id), mirar()),
    termino(id) {
      trabajan.delete(id)
      for (const [pedido, p] of pedidos) if (p.sesion === id) pedidos.delete(pedido)
      mirar()
    },
    pide: (id, pedido, texto) => (pedidos.set(pedido, { sesion: id, texto }), mirar()),
    contestado: (pedido) => (pedidos.delete(pedido), mirar()),
    parar: () => clearInterval(reloj),
  }
}

const PREGUNTA = "OpenCode te hace una pregunta"

function permiso(que, sobre) {
  const detalle = (Array.isArray(sobre) ? sobre : []).filter((x) => typeof x === "string" && x !== "*").join(", ")
  return `OpenCode quiere usar ${que || "una herramienta"}${detalle ? `: ${detalle}` : ""}`.replace(/\s+/g, " ").slice(0, 300)
}

const enZonda = /^[0-9a-f]{8,32}$/.test(PANEL) && path.isAbsolute(DATOS)

export default {
  id: "zonda",

  async tui(api) {
    if (!enZonda) return
    const estado = api.state.session
    const s = seguir({
      vista: () => (api.route.current.name === "session" ? api.route.current.params?.sessionID : undefined),
      padre: (id) => estado.get(id)?.parentID,
      actual: (id) => ({
        trabaja: ["busy", "retry"].includes(estado.status(id)?.type),
        pedidos: [
          ...(estado.permission(id) ?? []).map((p) => [p.id, permiso(p.permission, p.patterns)]),
          ...(estado.question(id) ?? []).map((p) => [p.id, PREGUNTA]),
        ],
      }),
      modelos: () =>
        api.state.ready ? api.state.provider.map((p) => `${p.id}:${Object.keys(p.models ?? {}).length}`).join() : "",
    })
    const al = (tipo, hacer) => api.event.on(tipo, (e) => hacer(e.properties ?? {}))
    al("session.status", (p) => (p.status?.type === "idle" ? s.termino(p.sessionID) : s.empezo(p.sessionID)))
    al("session.idle", (p) => s.termino(p.sessionID))
    al("permission.asked", (p) => s.pide(p.sessionID, p.id, permiso(p.permission, p.patterns)))
    al("permission.replied", (p) => s.contestado(p.requestID))
    al("question.asked", (p) => s.pide(p.sessionID, p.id, PREGUNTA))
    al("question.replied", (p) => s.contestado(p.requestID))
    al("question.rejected", (p) => s.contestado(p.requestID))
    api.lifecycle.onDispose(s.parar)
  },

  setup(contexto) {
    if (!enZonda) return
    const sesiones = contexto.data.session
    const s = seguir({
      vista() {
        const r = contexto.ui.router.current()
        return r.type === "session" ? r.sessionID : undefined
      },
      padre: (id) => sesiones.root(id),
      actual: (id) => ({
        trabaja: sesiones.status(id) === "running",
        pedidos: (sesiones.permission.list(id) ?? []).map((p) => [p.id, permiso(p.action, p.resources)]),
      }),
      modelos: () => (contexto.data.location.model.list() ?? []).map((m) => `${m.providerID}/${m.id}`).join(),
    })
    const parar = contexto.data.listen(({ details }) => {
      const p = details.data ?? {}
      switch (details.type) {
        case "session.execution.started":
          return s.empezo(p.sessionID)
        case "session.execution.succeeded":
        case "session.execution.failed":
        case "session.execution.interrupted":
          return s.termino(p.sessionID)
        case "permission.asked":
          return s.pide(p.sessionID, p.id, permiso(p.action, p.resources))
        case "permission.replied":
          return s.contestado(p.requestID)
        case "form.created":
          return s.pide(p.form?.sessionID ?? p.sessionID, p.form?.id ?? p.id, PREGUNTA)
        case "form.replied":
        case "form.cancelled":
          return s.contestado(p.id ?? p.formID)
      }
    })
    return () => {
      parar()
      s.parar()
    }
  },
}
