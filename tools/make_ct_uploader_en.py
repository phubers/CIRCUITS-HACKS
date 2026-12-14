"""Write tools/ct_uploader_en.html: the English version of the installer page tools/ct_uploader.html.

    python tools/make_ct_uploader_en.py           # write the English page
    python tools/make_ct_uploader_en.py --check   # exit 1 if the English page is not up to date

The Spanish page stays the source (upstream maintains it).  This script replaces its user-visible texts with English ones and keeps
everything else, the table of known firmware files (KNOWN) included, so a new build added to ct_uploader.html is also accepted by the English
page after a rerun.  The build descriptions in KNOWN stay as upstream wrote them, except the official firmware's.  Every text must be found:
if upstream changes a text, the script stops, and a check after the replacements stops on any Spanish text left outside KNOWN.
"""
from __future__ import annotations
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "tools" / "ct_uploader.html"
DST = ROOT / "tools" / "ct_uploader_en.html"

# (Spanish, English), applied in this order, every occurrence.  Longer texts first: the short ones are parts of them.
TEXTS = [
    ('<html lang="es">', '<html lang="en">'),
    ("Envía al Circuit Tracks solo firmwares verificados por SHA-256, con el mismo protocolo que Novation Components.",
     "Sends only firmware files with a known SHA-256 to the Circuit Tracks, with the same protocol as Novation Components."),
    ("Antes de empezar", "Before you start"),
    ("Cierra Novation Components y cualquier DAW o programa MIDI (en Windows, el puerto solo puede abrirlo una aplicación).",
     "Close Novation Components and all DAWs and MIDI programs (on Windows, only one application can open the port)."),
    ("Conecta el Circuit Tracks directamente por USB y <b>enciéndelo en modo bootloader: mantén Scales + Preset + Note al encenderlo</b>. "
     "Con un firmware en marcha, el envío puede acabar en «éxito» y el aparato seguir con la versión anterior (Beta 5.39, 2026-11-08).",
     "Connect the Circuit Tracks directly with USB and <b>start it in bootloader mode: hold Scales + Preset + Note while you switch it on</b>. "
     "With a running firmware, the transfer can end in “success” and the unit keeps the previous version (Beta 5.39, 2026-11-08)."),
    ("No desconectes la alimentación ni el USB durante la transferencia.",
     "Do not disconnect the power or the USB cable during the transfer."),
    (">sin acceso<", ">no access<"),
    ("Salida hacia el Tracks", "Output to the Tracks"),
    ("Entrada desde el Tracks", "Input from the Tracks"),
    ("3 · Envío", "3 · Send"),
    ("Pulsa «Identificar el dispositivo»: solo se envía al aparato en modo bootloader.",
     "Push “Identify the device”: the page sends only to a unit in bootloader mode."),
    ("Enviar firmware", "Send firmware"),
    (">Cancelar<", ">Cancel<"),
    ("<h2>Registro</h2>", "<h2>Log</h2>"),
    # messages
    ("el puerto no responde (¿se está reiniciando el aparato?)", "the port does not respond (is the unit restarting?)"),
    ('"bloque de longitud "', '"block of length "'),
    ('"byte no MIDI"', '"byte is not MIDI"'),
    ('"SysEx sin terminar"', '"SysEx without end"'),
    ('"cabecera no Novation"', '"header is not Novation"'),
    ('"orden de mensajes inesperado"', '"unexpected message order"'),
    ('"no es un firmware de Circuit Tracks (producto "', '"not a Circuit Tracks firmware (product "'),
    ('"tamaño inválido"', '"invalid size"'),
    ('"CRC no coincide"', '"CRC does not match"'),
    ('"acceso denegado: "', '"access denied: "'),
    ("MIDI: acceso concedido, ${midi.inputs.size} entradas y ${midi.outputs.size} salidas: ",
     "MIDI: access granted, ${midi.inputs.size} inputs and ${midi.outputs.size} outputs: "),
    ('"acceso concedido"', '"access granted"'),
    ("el puerto del Circuit Tracks ha desaparecido (¿se ha reiniciado o desconectado?)",
     "the Circuit Tracks port is gone (did it restart or disconnect?)"),
    ("el aparato se está reiniciando: espera a que arranque y pulsa «Permitir acceso MIDI»",
     "the unit is restarting: wait until it has started, then push “Allow MIDI access”"),
    ('"dispositivo desconectado"', '"device disconnected"'),
    ("el Circuit Tracks se ha desconectado o reiniciado: cuando esté listo, pulsa «Permitir acceso MIDI»",
     "the Circuit Tracks disconnected or restarted: when it is ready, push “Allow MIDI access”"),
    ("  ← recomendado", "  ← recommended"),
    ('"esperando respuesta…"', '"waiting for a reply…"'),
    ('"no es un Circuit Tracks"', '"not a Circuit Tracks"'),
    ('"modo " + d[8]', '"mode " + d[8]'),
    ('"Identidad: "', '"Identity: "'),
    ('"¿?"', '"?"'),
    ('"sin respuesta"', '"no reply"'),
    ('"no se pudo abrir el puerto: "', '"cannot open the port: "'),
    ("Archivo desconocido: no se enviará.", "Unknown file: it will not be sent."),
    ("imagen ${p.size} bytes · CRC ${p.crc.toString(16)} verificado · ${packets.length} mensajes",
     "image ${p.size} bytes · CRC ${p.crc.toString(16)} checked · ${packets.length} messages"),
    ("Archivo inválido: ", "Invalid file: "),
    ("Aparato en modo bootloader: listo para enviar.", "Unit in bootloader mode: ready to send."),
    ("El aparato está en ${devMode}: apágalo y enciéndelo con Scales + Preset + Note, luego «Identificar el dispositivo».",
     "The unit is in ${devMode}: switch it off, switch it on with Scales + Preset + Note held, then push “Identify the device”."),
    ('"inicio de actualización"', '"update start"'),
    ('"esperando confirmación: PULSA PLAY en el Circuit Tracks"', '"waiting for confirmation: PUSH PLAY on the Circuit Tracks"'),
    ('"cancelado en el dispositivo"', '"cancelled on the device"'),
    ('"se agotó el tiempo de confirmación"', '"the confirmation timed out"'),
    ('"FALLO (composición no viable)"', '"FAILED (composition not viable)"'),
    ('"recibido (composición no viable)"', '"received (composition not viable)"'),
    ('"FALLO (CRC)"', '"FAILED (CRC)"'),
    ('"ÉXITO"', '"SUCCESS"'),
    ("Se enviará:\\n${$(\"file\").files[0].name}\\n\\nal puerto: ${name}\\n\\nNo desconectes el Circuit Tracks hasta que termine. ¿Continuar?",
     "This file will be sent:\\n${$(\"file\").files[0].name}\\n\\nto the port: ${name}\\n\\nDo not disconnect the Circuit Tracks until the transfer ends. Continue?"),
    ('"cancelado por el usuario (el dispositivo descartará la actualización incompleta)"',
     '"cancelled by the user (the device discards the incomplete update)"'),
    ("Inicio: ${packets.length} mensajes → ", "Start: ${packets.length} messages → "),
    ('"tiempo de espera agotado; no se envió nada más"', '"timed out; nothing more was sent"'),
    ('"Transferido; esperando el informe del dispositivo…"', '"Transferred; waiting for the report of the device…"'),
    ('"Transfiriendo…"', '"Transferring…"'),
    ("`← estado ${c}", "`← status ${c}"),
    ('"PULSA PLAY en el Circuit Tracks para confirmar"', '"PUSH PLAY on the Circuit Tracks to confirm"'),
    ('"Actualización recibida correctamente. El Circuit Tracks se reiniciará e instalará el firmware: espera a que arranque."',
     '"Update received. The Circuit Tracks restarts and installs the firmware: wait until it has started."'),
    ("el aparato se reinicia: cuando haya arrancado, pulsa «Permitir acceso MIDI»",
     "the unit restarts: when it has started, push “Allow MIDI access”"),
    ('"El dispositivo rechazó la actualización; el firmware actual no se modifica."',
     '"The device refused the update; the current firmware does not change."'),
    ('"este navegador no soporta Web MIDI: usa Chrome o Edge"', '"this browser has no Web MIDI: use Chrome or Edge"'),
    ("«${p.name}»", "“${p.name}”"),
    # the button names, last (they are also inside the messages above)
    ("Permitir acceso MIDI", "Allow MIDI access"),
    ("Identificar el dispositivo", "Identify the device"),
    # the official firmware's description in KNOWN
    ("STOCK Circuit Tracks 1.2.1 (build 4486) — oficial de Novation", "STOCK Circuit Tracks 1.2.1 (build 4486): official Novation firmware"),
]

SPANISH = re.compile(r"[áéíóúñ¿¡«»]|\b(el|la|los|las|del|para|pulsa|aparato|envío|enviar|archivo|esperando|puerto|dispositivo)\b", re.I)


def build(src: str) -> str:
    out = src
    for es, en in TEXTS:
        if es not in out:
            raise SystemExit(f"make_ct_uploader_en: text not found in ct_uploader.html (did upstream change it?): {es[:70]!r}")
        out = out.replace(es, en)
    # nothing Spanish may be left outside the KNOWN table (its build descriptions stay as upstream wrote them)
    k0 = out.index("const KNOWN = {")
    k1 = out.index("\n};", k0)
    for n, line in enumerate((out[:k0] + out[k1:]).splitlines(), 1):
        code = line.split("//", 1)[0] if "//" in line and "://" not in line else line
        if SPANISH.search(code):
            raise SystemExit(f"make_ct_uploader_en: Spanish text left (add it to TEXTS): {line.strip()[:100]!r}")
    return out


def main(argv):
    text = build(SRC.read_text(encoding="utf-8"))
    if "--check" in argv:
        ok = DST.exists() and DST.read_text(encoding="utf-8") == text
        print("ct_uploader_en.html " + ("up to date" if ok else "NOT up to date: python tools/make_ct_uploader_en.py"))
        return 0 if ok else 1
    DST.write_text(text, encoding="utf-8")
    print(f"wrote {DST.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
