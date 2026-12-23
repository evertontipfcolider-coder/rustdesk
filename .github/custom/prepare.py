#!/usr/bin/env python3
"""Aplica nome, imagens e servidor do config.txt no codigo-fonte antes do build.

Uso: python .github/custom/prepare.py   (na raiz do repositorio)

Todo ponto alterado e conferido: se uma versao nova do RustDesk mudar o codigo,
o script para com uma mensagem clara em vez de gerar um .exe sem personalizacao.
"""
import base64
import hashlib
import json
import os
import re
import secrets
import sys
from pathlib import Path

from PIL import Image

ROOT = Path.cwd()
ASSETS = ROOT / ".github" / "assets"
FLUTTER_ASSETS = ROOT / "flutter" / "assets"


def fail(msg):
    print(f"::error::{msg}")
    sys.exit(1)


def warn(msg):
    print(f"::warning::{msg}")


def read_config():
    path = ROOT / "config.txt"
    if not path.is_file():
        fail("config.txt nao encontrado na raiz do repositorio.")
    cfg = {}
    for line in path.read_text(encoding="utf-8-sig").splitlines():
        line = line.strip()
        if line and not line.startswith("#") and "=" in line:
            key, value = line.split("=", 1)
            cfg[key.strip().upper()] = value.strip()
    # Campos preenchidos na tela "Run workflow" valem mais que o config.txt
    for key in ("APP_NAME", "FILE_NAME", "DIRECT_IP"):
        value = os.environ.get(f"INPUT_{key}", "").strip()
        if value:
            cfg[key] = value
    return cfg


def read_password():
    """Senha digitada em Run workflow ou, se vazia, o segredo CUSTOM_PASSWORD."""
    password = ""
    event = os.environ.get("GITHUB_EVENT_PATH")
    if event and Path(event).is_file():
        data = json.loads(Path(event).read_text(encoding="utf-8"))
        password = (data.get("inputs") or {}).get("password") or ""
    if password:
        # Esconde a senha (***) em todo o log a partir daqui
        masked = password.replace("%", "%25").replace("\r", "%0D").replace("\n", "%0A")
        print(f"::add-mask::{masked}", flush=True)
        source = "campo do Run workflow"
    else:
        password = os.environ.get("CUSTOM_PASSWORD", "")
        source = "segredo CUSTOM_PASSWORD"
    if not password:
        print("Senha fixa: nenhuma (sera usada a senha temporaria da tela).")
        return ""
    if password != password.strip():
        fail("A senha fixa tem espaco no comeco ou no fim.")
    print(f"Senha fixa: definida pelo {source}.")
    return password


def flag(cfg, key, default):
    value = cfg.get(key, "").lower() or default
    if value not in ("true", "false"):
        fail(f"{key} deve ser true ou false (recebido: {value}).")
    return value == "true"


def replace(rel, old, new, regex=False):
    path = ROOT / rel
    text = path.read_text(encoding="utf-8")
    count = len(re.findall(old, text, re.M)) if regex else text.count(old)
    if count != 1:
        fail(f"{rel}: esperava 1 ocorrencia de {old!r}, achei {count}. "
             "O codigo do RustDesk mudou; ajuste .github/custom/prepare.py.")
    if regex:
        text = re.sub(old, lambda _: new, text, flags=re.M)
    else:
        text = text.replace(old, new)
    path.write_text(text, encoding="utf-8", newline="\n")


def build_client_config(cfg, app_name):
    override = {}
    server = cfg.get("SERVER", "")
    key = cfg.get("KEY", "")
    if bool(server) != bool(key):
        fail("Preencha SERVER e KEY juntos (ou deixe os dois vazios).")
    if server:
        # O RustDesk exige a chave com o '=' final; muita gente copia sem ele.
        key = key.rstrip("=") + "="
        try:
            valid = len(base64.b64decode(key, validate=True)) == 32
        except ValueError:
            valid = False
        if not valid:
            fail("KEY invalida: copie o conteudo de id_ed25519.pub do servidor.")
        override["custom-rendezvous-server"] = server
        override["key"] = key
    for name, option in (("RELAY_SERVER", "relay-server"), ("API_SERVER", "api-server")):
        if cfg.get(name):
            override[option] = cfg[name]

    # Acesso por IP: o RustDesk vem com ele desligado
    direct_ip = flag(cfg, "DIRECT_IP", "true")
    override["direct-server"] = "Y" if direct_ip else "N"
    print(f"Acesso direto por IP: {'ligado (porta 21118)' if direct_ip else 'desligado'}.")

    theme = cfg.get("THEME", "").lower() or "system"
    if theme not in ("light", "dark", "system"):
        fail("THEME deve ser light, dark ou system.")

    client = {
        "app-name": app_name,
        "default-settings": {"theme": theme},
        "override-settings": override,
    }
    if flag(cfg, "IS_INCOMING_ONLY", "false"):
        client["conn-type"] = "incoming"
    if not flag(cfg, "ALLOW_INSTALL", "true"):
        client["disable-installation"] = "Y"

    if cfg.get("PASSWORD"):
        warn("PASSWORD do config.txt foi IGNORADO (arquivo publico). "
             "Apague a linha e preencha a senha em Run workflow.")
    password = read_password()
    if password:
        # Mesmo formato de preset_permanent_password_storage (hbb_common)
        salt = secrets.token_hex(16)
        digest = hashlib.sha256((password + salt).encode()).digest()
        client["password"] = "00" + base64.b64encode(digest).decode()
        client["salt"] = salt
    return client


def trimmed(path):
    image = Image.open(path).convert("RGBA")
    box = image.getchannel("A").getbbox()
    if box is None:
        fail(f"{path.name} esta totalmente transparente.")
    return image.crop(box)


def apply_images():
    icon_path = ASSETS / "icone.png"
    if icon_path.is_file():
        source = trimmed(icon_path)
        side = max(source.size)
        square = Image.new("RGBA", (side, side), (0, 0, 0, 0))
        square.paste(source, ((side - source.width) // 2, (side - source.height) // 2))

        def png(size, dest):
            square.resize((size, size), Image.LANCZOS).save(dest)

        big = square.resize((256, 256), Image.LANCZOS)
        sizes = [(s, s) for s in (16, 24, 32, 48, 64, 128, 256)]
        for dest in ("res/icon.ico", "flutter/windows/runner/resources/app_icon.ico",
                     "flutter/assets/icon.ico"):
            big.save(ROOT / dest, sizes=sizes)
        big.save(ROOT / "res/tray-icon.ico", sizes=[(32, 32)])
        for size, name in ((32, "32x32"), (64, "64x64"), (128, "128x128"),
                           (256, "128x128@2x")):
            png(size, ROOT / "res" / f"{name}.png")
        png(128, FLUTTER_ASSETS / "icon.png")
        print("Icone aplicado.")
    else:
        warn(".github/assets/icone.png nao existe; mantendo o icone do RustDesk.")

    for name in ("logo.png", "logo_light.png", "logo_dark.png"):
        path = ASSETS / name
        if path.is_file():
            logo = trimmed(path)
            logo.thumbnail((900, 180), Image.LANCZOS)  # area na tela: 300x60
            logo.save(FLUTTER_ASSETS / name)
            print(f"{name} aplicado.")


def apply_source(client, app_name, description):
    # 1) Configuracao embutida no binario, no lugar do custom.txt assinado
    (ROOT / "src/custom_client.json").write_text(
        json.dumps(client, ensure_ascii=True), encoding="utf-8")
    replace(
        "src/common.rs",
        "pub fn load_custom_client() {\n",
        "pub fn load_custom_client() {\n"
        "    apply_custom_client(include_bytes!(\"custom_client.json\"));\n"
        "}\n\n"
        "#[allow(dead_code)]\n"
        "fn load_signed_custom_client() {\n")
    replace(
        "src/common.rs",
        "        log::error!(\"Failed to dec custom client config\");\n"
        "        return;\n"
        "    };\n",
        "        log::error!(\"Failed to dec custom client config\");\n"
        "        return;\n"
        "    };\n"
        "    apply_custom_client(&data);\n"
        "}\n\n"
        "fn apply_custom_client(data: &[u8]) {\n")

    # 2) Pasta propria do portatil, para nao apagar a do RustDesk oficial
    replace("libs/portable/src/main.rs",
            'const APP_PREFIX: &str = "rustdesk";',
            f'const APP_PREFIX: &str = "{app_name.lower()}";')

    # 3) Propriedades dos executaveis (o copyright original e mantido)
    for key, value in (("ProductName", app_name), ("FileDescription", description),
                       ("OriginalFilename", f"{app_name}.exe")):
        replace("libs/portable/Cargo.toml", rf"^{key} = .*$",
                f'{key} = "{value}"', regex=True)
        replace("flutter/windows/runner/Runner.rc", rf'^( *)VALUE "{key}", .*$',
                f'            VALUE "{key}", "{value}" "\\0"', regex=True)


def slim_vcpkg():
    # Sem os codecs de hardware estas bibliotecas nao sao usadas.
    path = ROOT / "vcpkg.json"
    data = json.loads(path.read_text(encoding="utf-8"))
    data["dependencies"] = [d for d in data["dependencies"]
                            if d["name"] not in ("ffmpeg", "mfx-dispatch")]
    data.pop("overrides", None)
    path.write_text(json.dumps(data, indent=2), encoding="utf-8", newline="\n")


def main():
    cfg = read_config()
    app_name = cfg.get("APP_NAME", "")
    if not re.fullmatch(r"[A-Za-z][A-Za-z0-9_-]{1,29}", app_name):
        fail(f"APP_NAME invalido ({app_name!r}): use 2 a 30 letras sem acento, "
             "numeros, - ou _, comecando por letra e sem espacos.")
    if app_name.lower() == "rustdesk":
        fail("APP_NAME precisa ser diferente de RustDesk.")
    file_name = cfg.get("FILE_NAME", "") or app_name
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]{0,59}", file_name):
        fail("FILE_NAME invalido: use letras sem acento, numeros, ponto, - ou _.")
    file_name = re.sub(r"\.exe$", "", file_name, flags=re.I)
    description = cfg.get("COMPANY", "") or app_name
    if re.search(r'["\\]', description):
        fail("COMPANY nao pode conter aspas nem barra invertida.")

    client = build_client_config(cfg, app_name)
    apply_images()
    apply_source(client, app_name, description)
    slim_vcpkg()

    output = os.environ.get("GITHUB_OUTPUT")
    if output:
        with open(output, "a", encoding="utf-8") as fh:
            fh.write(f"app_name={app_name}\nfile_name={file_name}\n")
    print(f"Pronto: {app_name} -> {file_name}.exe")


if __name__ == "__main__":
    main()
