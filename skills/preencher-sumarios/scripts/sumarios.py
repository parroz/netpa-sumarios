#!/usr/bin/env python3
"""
Lançar sumários no netPA (Universidade Lusófona) a partir de um ficheiro TOML.

Uso:
    python3 sumarios.py listar [--todos]   (--todos inclui as já lançadas, com o título)
    python3 sumarios.py lancar semana.toml [--simular | --confirmar]

Configuração em netpa.toml (user, password, ano_letivo, uc opcional),
procurado na pasta atual e acima; ver netpa.exemplo.toml.

Só usa a biblioteca standard do Python (3.11+).
"""

import argparse
import datetime as dt
import fnmatch
import getpass
import html
import http.cookiejar
import json
import os
import re
import subprocess
import sys
import tomllib
import urllib.error
import urllib.parse
import urllib.request
from html.parser import HTMLParser
from pathlib import Path

BASE = "https://secretaria.virtual.ensinolusofona.pt/netpa/"
AQUI = Path(__file__).resolve().parent

TIPOS = {
    "teórica": "1", "teorica": "1",
    "teórico-prática": "2", "teorico-pratica": "2",
    "prática": "3", "pratica": "3",
    "seminário": "4", "seminario": "4",
    "laboratorial": "5",
}
NOMES_TIPOS = {"1": "Teórica", "2": "Teórico-prática", "3": "Prática", "4": "Seminário", "5": "Laboratorial"}


# --------------------------------------------------------------------------- http

class NetPA:
    def __init__(self):
        self.jar = http.cookiejar.CookieJar()
        self.opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(self.jar))
        self.opener.addheaders = [("User-Agent", "netpa-sumarios/1.0")]

    def _abrir(self, caminho, dados=None, cabecalhos=None):
        corpo = urllib.parse.urlencode(dados).encode("utf-8") if dados is not None else None
        pedido = urllib.request.Request(BASE + caminho, data=corpo, headers=cabecalhos or {})
        with self.opener.open(pedido, timeout=60) as r:
            return r.read().decode("utf-8", errors="replace")

    def login(self, user, password):
        self._abrir("page")  # obtém o JSESSIONID
        resposta = self._abrir(
            "ajax?stage=loginstage",
            {"_user": user, "_pass": password, "_formsubmitstage": "loginstage",
             "_formsubmitname": "login", "ajax_mode": "true"},
            {"X-Requested-With": "XMLHttpRequest"},
        )
        if '"success":true' not in resposta.replace(" ", ""):
            sys.exit("Login falhou. Verifique o utilizador e a password.")

    def aulas(self, ano_letivo):
        q = urllib.parse.urlencode({
            "limit": -1, "page": 1, "start": 0, "codeLetivo": ano_letivo,
            "modecoordenacaocursoactive": "false", "modegestaoucactive": "false",
            "codeEstado": "null", "codeInstituicao": "null", "codePeriodo": "null",
            "codeTipoOcupacao": "null", "dataInicio": "null", "dataFim": "null",
            "pesquisaLivre": "null", "codeDiscip": "null", "codeCurso": "null",
            "codeTurmaUnica": "null", "codeTurma": "null", "_listingInstanceID": "",
        })
        dados = json.loads(self._abrir("ajax/listaraulas/aulas?" + q))
        return [Aula(a) for a in dados["result"]]

    def lancar(self, aula, presencas, tipo, resumo, texto_html, bibliografia="", observacoes="", link=""):
        pagina = self._abrir(aula.link_lancar)
        campos = ler_formulario(pagina, "createUpdateSumario")
        if campos is None:
            raise RuntimeError("formulário de sumário não encontrado (a aula ainda está aberta para lançamento?)")
        # o nº de inscritos não vem no HTML (lá aparece 0); a página pede-o por ajax: "presenças:faltas:inscritos"
        totais = json.loads(self._abrir("ajax/MarcarFaltasAlunos/totalPresencas", {
            "modegestaoucactive": "false", "campoReferencia": campos["campoReferencia"],
            "dateOcupacao": campos["dtOcupacao"], "nrOcupacao": campos["nrOcupacao"],
            "nrDetalhe": campos["nrDetalhe"],
        }, {"X-Requested-With": "XMLHttpRequest"}))
        inscritos = str(totais["result"]).split(":")[-1]
        presencas = inscritos if presencas is None else str(presencas)
        if not presencas.isdigit() or int(presencas) <= 0:
            raise RuntimeError(f"nº de presenças inválido ({presencas!r}); indique 'presencas' no ficheiro")
        campos.update({
            "nrTotalAlunos": inscritos,
            "nrPresencas": presencas,
            "tipoAula": tipo,
            "tipoAulaDesc": NOMES_TIPOS[tipo],
            "titulo": resumo,
            "descricao": texto_html,
            "bibliografia": bibliografia,
            "observacoes": observacoes,
            "linkAula": link,
            # o JS do netPA copia a etiqueta do botão clicado para este campo; vazio = o servidor não grava
            "submitAction": "Lançar",
        })
        self._abrir("page?stage=createeditsumario", campos)
        return presencas


class Aula:
    def __init__(self, j):
        self.j = j
        self.id = j["ID"]
        self.data = dt.datetime.strptime(j["DT_OCUPACAO"], "%d-%m-%Y").date()
        self.hora = j["horaCalcField"]
        self.uc_turma = j["DS_DISCIP_TURMA"]          # "Nome da UC (123) / LD01XXXX01"
        self.uc, _, self.turma = self.uc_turma.rpartition(" / ")
        self.cod_uc = self.id.split(":")[4]
        self.estado = j["estadoCalcField"]
        # Título do sumário já lançado; pode vir com HTML e entidades.
        resumo = html.unescape(re.sub(r"<[^>]+>", " ", j.get("resumoCalcField") or ""))
        self.resumo = " ".join(resumo.split())
        m = re.search(r'href="(page\?stage=CreateEditSumario[^"]+)"[^>]*title="Lançar"', j["accaoCalcField"])
        self.link_lancar = html.unescape(m.group(1)) if m else None

    @property
    def por_lancar(self):
        return self.link_lancar is not None

    def __str__(self):
        return f"{self.data:%Y-%m-%d %a} {self.hora:13} {self.uc_turma:42} {self.estado}"


class _FormParser(HTMLParser):
    def __init__(self, nome):
        super().__init__(convert_charrefs=True)
        self.nome, self.dentro, self.campos, self.encontrado = nome, False, {}, False
        self._textarea = None

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == "form" and (a.get("id") == self.nome or a.get("name") == self.nome):
            self.dentro = self.encontrado = True
        elif self.dentro and tag == "input" and a.get("name") and a.get("type", "text") not in ("submit", "button"):
            self.campos[a["name"]] = a.get("value", "")
        elif self.dentro and tag == "textarea" and a.get("name"):
            self._textarea = a["name"]
            self.campos[a["name"]] = ""

    def handle_data(self, data):
        if self._textarea:
            self.campos[self._textarea] += data

    def handle_endtag(self, tag):
        if tag == "textarea":
            self._textarea = None
        elif tag == "form" and self.dentro:
            self.dentro = False


def ler_formulario(pagina, nome):
    p = _FormParser(nome)
    p.feed(pagina)
    return p.campos if p.encontrado else None


# --------------------------------------------------------------------------- config

def encontrar_config():
    """NETPA_CONFIG, ou netpa.toml na pasta atual ou acima, ou ~/.config/netpa/netpa.toml, ou config.toml junto ao script."""
    if os.environ.get("NETPA_CONFIG"):
        return Path(os.environ["NETPA_CONFIG"])
    pasta = Path.cwd().resolve()
    for p in [pasta, *pasta.parents]:
        if (p / "netpa.toml").exists():
            return p / "netpa.toml"
    for f in (Path.home() / ".config" / "netpa" / "netpa.toml", AQUI / "config.toml"):
        if f.exists():
            return f
    return None


def carregar_config():
    ficheiro = encontrar_config()
    if ficheiro is None:
        sys.exit("Falta netpa.toml (com user, password e ano_letivo) na pasta da cadeira. "
                 "Veja netpa.exemplo.toml.")
    with open(ficheiro, "rb") as f:
        cfg = tomllib.load(f)
    for campo in ("user", "ano_letivo"):
        if not cfg.get(campo):
            sys.exit(f"{ficheiro}: falta '{campo}'")
    return cfg


def obter_password(cfg):
    if cfg.get("password"):
        return cfg["password"]
    user = cfg["user"]
    if os.environ.get("NETPA_PASSWORD"):
        return os.environ["NETPA_PASSWORD"]
    try:  # Keychain do macOS
        r = subprocess.run(["security", "find-generic-password", "-s", "netpa", "-a", user, "-w"],
                           capture_output=True, text=True)
        if r.returncode == 0 and r.stdout.strip():
            return r.stdout.strip()
    except FileNotFoundError:
        pass
    return getpass.getpass(f"Password netPA para {user}: ")


def texto_para_html(texto):
    texto = texto.strip()
    if not texto.startswith("<"):  # se não for já HTML
        texto = "\n".join(f"<p>{html.escape(l.strip(), quote=False)}</p>" for l in texto.splitlines() if l.strip())
    # como o CKEditor do netPA: tudo o que não é ASCII vai como entidade (ⁿ, →, − sobrevivem a uma BD Latin-1)
    return texto.encode("ascii", "xmlcharrefreplace").decode("ascii")


def ligar(cfg):
    netpa = NetPA()
    netpa.login(cfg["user"], obter_password(cfg))
    return netpa


# --------------------------------------------------------------------------- comandos

def cmd_listar(args):
    cfg = carregar_config()
    aulas = [a for a in ligar(cfg).aulas(cfg["ano_letivo"]) if da_uc(a, cfg)]
    if not args.todos:
        aulas = [a for a in aulas if a.estado != "Lançado"]
    for a in sorted(aulas, key=lambda a: (a.data, a.hora)):
        print(a)
        if a.resumo:
            print(f"    {a.resumo}")
    faltou = [a for a in aulas if a.estado == "Faltou"]
    if faltou:
        print(f"\n⚠️  {len(faltou)} aula(s) marcadas 'Faltou' (prazo expirado). "
              "Estas já não se podem lançar: é preciso pedir extensão de lançamento no netPA.")


def da_uc(aula, cfg):
    """Se o netpa.toml tiver 'uc', só interessam as aulas dessa UC (uma pasta por cadeira)."""
    return "uc" not in cfg or str(cfg["uc"]) in (aula.cod_uc, aula.uc)


def corresponde(aula, s):
    if not any(fnmatch.fnmatch(aula.turma, p) for p in s.get("turmas", ["*"])):
        return False
    if "uc" in s and str(s["uc"]) not in (aula.cod_uc, aula.uc):
        return False
    if "datas" in s and aula.data.isoformat() not in [str(d) for d in s["datas"]]:
        return False
    return True


def cmd_lancar(args):
    cfg = carregar_config()
    with open(args.ficheiro, "rb") as f:
        semana = tomllib.load(f)

    de = dt.date.fromisoformat(str(semana["de"]))
    ate = dt.date.fromisoformat(str(semana.get("ate", de + dt.timedelta(days=6))))
    sumarios = semana.get("sumario", [])
    for i, s in enumerate(sumarios, 1):
        tipo = TIPOS.get(str(s.get("tipo", "")).lower())
        if not tipo:
            sys.exit(f"Sumário {i}: 'tipo' tem de ser um de {', '.join(NOMES_TIPOS.values())}")
        s["_tipo"] = tipo
        for campo in ("resumo", "texto"):
            if not str(s.get(campo, "")).strip():
                sys.exit(f"Sumário {i}: falta '{campo}'")
        if len(s["resumo"].strip()) > 100:
            sys.exit(f"Sumário {i}: 'resumo' tem {len(s['resumo'].strip())} caracteres (máximo 100 no netPA)")

    netpa = ligar(cfg)
    aulas = [a for a in netpa.aulas(cfg["ano_letivo"]) if de <= a.data <= ate and da_uc(a, cfg)]
    aulas.sort(key=lambda a: (a.data, a.hora))

    plano, sem_sumario, fechadas = [], [], []
    for a in aulas:
        if not a.por_lancar:
            if a.estado != "Lançado":
                fechadas.append(a)
            continue
        candidatos = [s for s in sumarios if corresponde(a, s)]
        if len(candidatos) == 1:
            plano.append((a, candidatos[0]))
        elif not candidatos:
            sem_sumario.append(a)
        else:
            sys.exit(f"Aula {a} corresponde a mais do que um sumário; use 'turmas', 'uc' ou 'datas' para desambiguar.")

    # a mesma secção aplicada duas vezes à mesma turma é quase certamente um engano
    vistos = {}
    for a, s in plano:
        chave = (id(s), a.turma)
        if chave in vistos:
            sys.exit(f"A turma {a.turma} tem duas aulas nesta semana ({vistos[chave]:%d-%m} e {a.data:%d-%m}) "
                     "com o mesmo sumário. Separe-as com 'datas = [...]'.")
        vistos[chave] = a.data

    print(f"Semana {de:%d-%m-%Y} a {ate:%d-%m-%Y}\n")
    if plano:
        print("A lançar:")
        for a, s in plano:
            pres = s.get("presencas", "nº inscritos")
            print(f"  {a.data:%a %d-%m} {a.hora}  {a.uc_turma}\n"
                  f"      {NOMES_TIPOS[s['_tipo']]} | {s['resumo']} | presenças: {pres}")
    if sem_sumario:
        print("\nPor lançar mas sem sumário no ficheiro (ignoradas):")
        for a in sem_sumario:
            print("  ", a)
    if fechadas:
        print("\n⚠️  Já fora de prazo — precisam de pedido de extensão no netPA:")
        for a in fechadas:
            print("  ", a)
    if not plano:
        print("\nNada para lançar.")
        return
    if args.simular:
        print("\n(simulação — nada foi enviado)")
        return

    if args.confirmar:
        print(f"\nA lançar {len(plano)} sumário(s) (--confirmar).")
    elif input(f"\nLançar {len(plano)} sumário(s)? [s/N] ").strip().lower() not in ("s", "sim", "y"):
        print("Cancelado.")
        return

    for a, s in plano:
        try:
            pres = netpa.lancar(a, s.get("presencas"), s["_tipo"], s["resumo"].strip(),
                                texto_para_html(s["texto"]), s.get("bibliografia", ""),
                                s.get("observacoes", ""), s.get("link", ""))
            print(f"  enviado  {a.data:%d-%m} {a.turma} (presenças {pres})")
        except Exception as e:
            print(f"  ERRO     {a.data:%d-%m} {a.turma}: {e}")

    # confirma no próprio netPA
    estado = {x.id: x for x in netpa.aulas(cfg["ano_letivo"])}
    print("\nEstado no netPA:")
    falhas = 0
    for a, _ in plano:
        novo = estado.get(a.id)
        ok = novo is not None and not novo.por_lancar
        falhas += not ok
        print(f"  {'✓' if ok else '✗'} {a.data:%d-%m} {a.turma:12} {novo.estado if novo else '?'}")
    if falhas:
        sys.exit(f"\n{falhas} sumário(s) não ficaram lançados — verifique no browser.")


def main():
    p = argparse.ArgumentParser(description="Lançar sumários no netPA")
    sub = p.add_subparsers(dest="cmd", required=True)
    l = sub.add_parser("listar", help="lista aulas por lançar / fora de prazo")
    l.add_argument("--todos", action="store_true", help="inclui as já lançadas, com o título de cada sumário")
    l.set_defaults(func=cmd_listar)
    s = sub.add_parser("lancar", help="lança os sumários de um ficheiro de semana")
    s.add_argument("ficheiro")
    s.add_argument("--simular", action="store_true", help="mostra o que faria, sem enviar")
    s.add_argument("--confirmar", action="store_true", help="não pede confirmação (já foi dada noutro lado)")
    s.set_defaults(func=cmd_lancar)
    args = p.parse_args()
    try:
        args.func(args)
    except urllib.error.URLError as e:
        sys.exit(f"Não consegui ligar ao netPA ({BASE}): {e.reason}. "
                 "Se estiver num ambiente com rede restrita, o domínio secretaria.virtual.ensinolusofona.pt tem de estar permitido.")


if __name__ == "__main__":
    main()
