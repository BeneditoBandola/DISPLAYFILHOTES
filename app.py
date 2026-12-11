import streamlit as st
import pandas as pd
from fpdf import FPDF
from datetime import datetime, date
from zoneinfo import ZoneInfo
import xml.etree.ElementTree as ET
import json
import os
import re
import io
import time
import base64
import unicodedata
import requests
import smtplib
from email.mime.multipart import MIMEMultipart
from email.mime.base import MIMEBase
from email.mime.text import MIMEText
from email.mime.image import MIMEImage
from email import encoders

st.set_page_config(page_title="Emissão Rápida - Displays", layout="centered")

TZ_BR = ZoneInfo("America/Sao_Paulo")

def agora_br():
    return datetime.now(TZ_BR)

# --- ESTILIZAÇÃO DO TEMA (ALTO CONTRASTE, SEM "PRETO NO PRETO") ---
st.markdown("""
    <style>
    .stApp { background-color: #FFFFFF !important; color: #111111 !important; }
    h1, h2, h3, h4, p, label, .stMarkdown, .stMarkdown p, .stMarkdown span, .stMarkdown li {
        color: #111111 !important;
    }

    div[data-baseweb="select"] > div,
    div[data-baseweb="select"] span,
    input,
    textarea,
    div[data-testid="stNumberInput"] input,
    div[data-testid="stDateInput"] input {
        background-color: #FFFFFF !important;
        color: #111111 !important;
        border: 1px solid #BDBDBD !important;
    }

    ul[data-baseweb="menu"] { background-color: #FFFFFF !important; }
    li[data-baseweb="menu-item"], li[data-baseweb="menu-item"] * {
        color: #111111 !important;
        background-color: #FFFFFF !important;
    }

    div.stButton > button,
    div.stDownloadButton > button {
        background-color: #D32F2F !important;
        border: none !important;
        font-weight: bold;
    }
    div.stButton > button *,
    div.stDownloadButton > button * { color: #FFFFFF !important; }
    div.stButton > button:hover,
    div.stDownloadButton > button:hover { background-color: #B71C1C !important; }

    div[data-testid="stCheckbox"] label,
    div[data-testid="stCheckbox"] span,
    div[role="radiogroup"] label,
    div[role="radiogroup"] span {
        color: #111111 !important;
    }

    div[data-testid="stExpander"] details,
    div[data-testid="stExpander"] summary,
    div[data-testid="stExpander"] summary * {
        background-color: #F4F6F8 !important;
        color: #111111 !important;
    }

    button[data-baseweb="tab"] {
        background-color: #F4F6F8 !important;
        color: #111111 !important;
        border-radius: 6px 6px 0 0 !important;
    }
    button[data-baseweb="tab"][aria-selected="true"] {
        background-color: #FFFFFF !important;
        color: #D32F2F !important;
        font-weight: bold !important;
        border-bottom: 2px solid #D32F2F !important;
    }

    div[data-testid="stAlert"],
    div[data-testid="stAlert"] * {
        background-color: #EBF3FA !important;
        color: #0D3B66 !important;
    }

    div[data-testid="stFileUploaderDropzone"] {
        background-color: #F8F9FA !important;
        border: 1px dashed #9E9E9E !important;
        color: #111111 !important;
    }
    div[data-testid="stFileUploaderDropzone"] *,
    div[data-testid="stFileUploaderDropzone"] small,
    div[data-testid="stFileUploaderDropzone"] span {
        color: #111111 !important;
    }
    div[data-testid="stFileUploaderDropzone"] button {
        background-color: #FFFFFF !important;
        color: #111111 !important;
        border: 1px solid #9E9E9E !important;
    }
    </style>
""", unsafe_allow_html=True)

# --- FUNÇÕES DE ALERTA PERSONALIZADAS ---
def alerta_sucesso(texto):
    st.markdown(f'<div style="background-color: #E8F5E9; padding: 12px; border-radius: 5px; border-left: 5px solid #4CAF50; color: #1B5E20; font-weight: bold; margin-bottom: 15px;">{texto}</div>', unsafe_allow_html=True)

def alerta_aviso(texto):
    st.markdown(f'<div style="background-color: #FFF3E0; padding: 12px; border-radius: 5px; border-left: 5px solid #FF9800; color: #E65100; font-weight: bold; margin-bottom: 15px;">{texto}</div>', unsafe_allow_html=True)

def alerta_erro(texto):
    st.markdown(f'<div style="background-color: #FFEBEE; padding: 12px; border-radius: 5px; border-left: 5px solid #F44336; color: #B71C1C; font-weight: bold; margin-bottom: 15px;">{texto}</div>', unsafe_allow_html=True)


# --- 1. E-MAILS E CONFIGURAÇÕES ---
EMAILS_FILIAIS = {
    "São João da Boa Vista": ["faturamentosjbv@minassal.com.br", "patricia.anunciacao@minassal.com.br"],
    "São José do Rio Preto": ["faturamentosjrp@minassal.com.br"],
    "Poços de Caldas": ["faturamentopc2@minassal.com.br"],
    "Juiz de Fora": ["faturamentojf@minassal.com.br"]
}

TODAS_FILIAIS = list(EMAILS_FILIAIS.keys())

MEUS_EMAILS = [
    "beneditobandola@gmail.com",
    "benedito.bandola@minassal.com.br"
]

GRUPOS_PADRAO = ["Royal", "Mars", "Outro"]

ARQUIVO_JSON_DISPLAYS = "displays.json"
ARQUIVO_JSON_SAIDAS = "saidas_displays.json"
ARQUIVO_JSON_ENTRADAS = "entradas_displays.json"
ARQUIVO_JSON_NOTAS = "notas_fiscais.json"
ARQUIVO_JSON_PRESETS = "presets_email.json"
ARQUIVO_TXT_LEGADO = "displays.txt"
PASTA_IMAGENS = "imagens_displays"

DISPLAYS_NO_CODIGO = [
    "DISPLAY MINI CLIENTES - FILHOTES",
    "DISPLAY SLIM WET",
    "DISPLAY DE CHÃO FLEX 536 4B"
]

CODIGOS_ROYAL_PADRAO = {
    "DISPLAY MINI CLIENTES - FILHOTES": "ROYMMK2952",
    "DISPLAY DE CHÃO FLEX 536 4B": "ROYMMK2982"
}


# --- HELPERS DE GRUPO / FABRICANTE / FORNECEDOR ---
def _normalizar_grupo(grupo_txt, nome_item="", cod_mestre="", forn=""):
    g = str(grupo_txt or "").strip()
    if g and g.lower() not in ("outro", "nenhum", "sem grupo", "-"):
        return g.title() if g.lower() in ("royal", "mars") else g.upper()

    combinado = f"{nome_item} {cod_mestre} {forn}".upper()
    if "ROYAL" in combinado or combinado.strip().startswith("ROY"):
        return "Royal"
    if "MARS" in combinado:
        return "Mars"
    return "Geral"


# --- REGRAS DE AMOSTRA E VENCIMENTO ---
def _parse_data_flexivel(valor):
    if valor is None or valor == "":
        return None
    if isinstance(valor, datetime):
        return valor.date()
    if isinstance(valor, date):
        return valor
    txt = str(valor).strip()
    if not txt:
        return None
    for fmt in ("%d/%m/%Y", "%Y-%m-%d", "%d/%m/%Y %H:%M"):
        try:
            return datetime.strptime(txt[:len(fmt)] if " " in fmt else txt, fmt).date()
        except ValueError:
            continue
    return None

def _formatar_data_br(dt_obj):
    if not dt_obj:
        return ""
    return dt_obj.strftime("%d/%m/%Y")

def _eh_amostra(nome_item="", data_vencimento=None, forcar_amostra=False):
    if forcar_amostra:
        return True
    nome_limpo = str(nome_item or "").strip().upper()
    if nome_limpo.startswith("AM"):
        return True
    return _parse_data_flexivel(data_vencimento) is not None

def _status_vencimento(data_vencimento):
    dt_v = _parse_data_flexivel(data_vencimento)
    if not dt_v:
        return None, "Sem data de vencimento"
    hoje = agora_br().date()
    dias = (dt_v - hoje).days
    if dias < 0:
        return dias, f"Vencida há {abs(dias)} dia(s)"
    if dias == 0:
        return 0, "Vence HOJE"
    if dias <= 7:
        return dias, f"Vence em {dias} dia(s) (URGENTE)"
    if dias <= 15:
        return dias, f"Vence em {dias} dia(s) (ATENÇÃO)"
    return dias, f"Restam {dias} dia(s)"


# --- LEITURA DE XML NF-E E CHAVE DE 44 DÍGITOS ---
def _extrair_validade_de_texto(texto):
    if not texto:
        return ""
    m_br = re.search(r"(?:VAL(?:IDADE)?|VENC(?:IMENTO)?|VALID)[^\d]{0,10}(\d{2}/\d{2}/\d{4})", str(texto), re.IGNORECASE)
    if m_br:
        return m_br.group(1)
    m_iso = re.search(r"(?:VAL(?:IDADE)?|VENC(?:IMENTO)?|VALID)[^\d]{0,10}(\d{4}-\d{2}-\d{2})", str(texto), re.IGNORECASE)
    if m_iso:
        dt_p = _parse_data_flexivel(m_iso.group(1))
        return _formatar_data_br(dt_p)
    return ""

def _interpretar_xml_nfe(conteudo_bytes):
    try:
        texto_xml = conteudo_bytes.decode("utf-8-sig", errors="replace")
        raiz = ET.fromstring(texto_xml)
    except Exception as e:
        return None, f"Não foi possível ler o arquivo XML: {e}"

    def _local_tag(el):
        return el.tag.split("}")[-1] if "}" in el.tag else el.tag

    def _buscar_texto(no_raiz, caminho_tags):
        atual = no_raiz
        for tag_alvo in caminho_tags:
            encontrado = None
            for filho in atual:
                if _local_tag(filho) == tag_alvo:
                    encontrado = filho
                    break
            if encontrado is None:
                return ""
            atual = encontrado
        return (atual.text or "").strip()

    def _buscar_primeiro_em_qualquer_nivel(no_raiz, tag_alvo):
        for el in no_raiz.iter():
            if _local_tag(el) == tag_alvo and (el.text or "").strip():
                return (el.text or "").strip()
        return ""

    inf_nfe = None
    for el in raiz.iter():
        if _local_tag(el) == "infNFe":
            inf_nfe = el
            break

    base_nfe = inf_nfe if inf_nfe is not None else raiz

    numero_nf = _buscar_texto(base_nfe, ["ide", "nNF"]) or _buscar_primeiro_em_qualquer_nivel(base_nfe, "nNF")
    numero_nf = numero_nf.lstrip("0") or numero_nf

    dh_emi = (
        _buscar_texto(base_nfe, ["ide", "dhEmi"])
        or _buscar_texto(base_nfe, ["ide", "dEmi"])
        or _buscar_primeiro_em_qualquer_nivel(base_nfe, "dhEmi")
        or _buscar_primeiro_em_qualquer_nivel(base_nfe, "dEmi")
    )
    data_emissao_obj = None
    if dh_emi:
        m_data = re.search(r"(\d{4}-\d{2}-\d{2})", dh_emi)
        if m_data:
            data_emissao_obj = _parse_data_flexivel(m_data.group(1))
        else:
            data_emissao_obj = _parse_data_flexivel(dh_emi)

    nome_emit = (
        _buscar_texto(base_nfe, ["emit", "xFant"])
        or _buscar_texto(base_nfe, ["emit", "xNome"])
        or _buscar_primeiro_em_qualquer_nivel(base_nfe, "xFant")
        or _buscar_primeiro_em_qualquer_nivel(base_nfe, "xNome")
    ).upper()

    chave_44 = ""
    if inf_nfe is not None:
        id_attr = str(inf_nfe.attrib.get("Id", "") or "")
        dig_id = re.sub(r"\D+", "", id_attr)
        if len(dig_id) == 44:
            chave_44 = dig_id
    if not chave_44:
        ch_prot = _buscar_primeiro_em_qualquer_nivel(raiz, "chNFe")
        dig_prot = re.sub(r"\D+", "", ch_prot)
        if len(dig_prot) == 44:
            chave_44 = dig_prot

    itens_extraidos = []
    for det in base_nfe.iter():
        if _local_tag(det) != "det":
            continue
        prod_el = None
        inf_ad_prod = ""
        for filho in det:
            lt = _local_tag(filho)
            if lt == "prod":
                prod_el = filho
            elif lt == "infAdProd":
                inf_ad_prod = (filho.text or "").strip()

        if prod_el is None:
            continue

        c_prod = _buscar_texto(prod_el, ["cProd"]).upper()
        x_prod = _buscar_texto(prod_el, ["xProd"]).upper()
        q_com_raw = _buscar_texto(prod_el, ["qCom"]) or _buscar_texto(prod_el, ["qTrib"]) or "1"

        try:
            qtd_num = max(1, int(round(float(q_com_raw.replace(",", ".")))))
        except ValueError:
            qtd_num = 1

        d_val_rastro = ""
        for sub_p in prod_el:
            if _local_tag(sub_p) == "rastro":
                d_val_rastro = _buscar_texto(sub_p, ["dVal"])
                break

        venc_txt = ""
        if d_val_rastro:
            dt_r = _parse_data_flexivel(d_val_rastro)
            venc_txt = _formatar_data_br(dt_r)
        if not venc_txt:
            venc_txt = _extrair_validade_de_texto(f"{x_prod} {inf_ad_prod}")

        if x_prod:
            itens_extraidos.append({
                "material_lote": x_prod,
                "cod_mestre": c_prod,
                "forn": nome_emit,
                "grupo": _normalizar_grupo("", nome_item=x_prod, cod_mestre=c_prod, forn=nome_emit),
                "qtd": qtd_num,
                "data_vencimento": venc_txt
            })

    if not itens_extraidos and not numero_nf:
        return None, "O XML não parece ser uma NF-e válida com itens."

    return {
        "numero_nota": numero_nf,
        "data_emissao": data_emissao_obj,
        "fornecedor": nome_emit,
        "chave_nfe": chave_44,
        "itens": itens_extraidos
    }, "OK"

def _interpretar_chave_nfe(chave_raw):
    somente_digitos = re.sub(r"\D+", "", str(chave_raw or ""))
    if len(somente_digitos) != 44:
        return None, "A chave de acesso da NF-e deve conter exatamente 44 dígitos numéricos."

    aamm = somente_digitos[2:6]
    cnpj = somente_digitos[6:20]
    modelo = somente_digitos[20:22]
    serie = somente_digitos[22:25].lstrip("0") or "0"
    numero_nf = somente_digitos[25:34].lstrip("0") or "0"

    ano_full = f"20{aamm[0:2]}"
    mes_str = aamm[2:4]
    cnpj_fmt = f"{cnpj[0:2]}.{cnpj[2:5]}.{cnpj[5:8]}/{cnpj[8:12]}-{cnpj[12:14]}"

    resultado = {
        "chave": somente_digitos,
        "numero_nota": numero_nf,
        "serie": serie,
        "modelo": modelo,
        "cnpj_emitente": cnpj_fmt,
        "competencia": f"{mes_str}/{ano_full}",
        "data_sugerida": None,
        "fornecedor_sugerido": f"CNPJ {cnpj_fmt}",
        "itens_sugeridos": []
    }

    try:
        ano_i = int(ano_full)
        mes_i = int(mes_str)
        if 1 <= mes_i <= 12:
            resultado["data_sugerida"] = date(ano_i, mes_i, 1)
    except ValueError:
        pass

    return resultado, "OK"


# --- PERSISTÊNCIA SEGURA VIA API DO GITHUB + DISCO LOCAL (COM CACHE E RETRY) ---
@st.cache_resource
def _get_http_session():
    return requests.Session()

def _github_config():
    try:
        token = str(st.secrets.get("GITHUB_TOKEN", "") or "").strip()
        repo = str(st.secrets.get("GITHUB_REPO", "") or "").strip()
        branch = str(st.secrets.get("GITHUB_BRANCH", "main") or "main").strip()
    except Exception:
        token, repo, branch = "", "", "main"
    return token, repo, branch

def github_ativo():
    token, repo, _ = _github_config()
    return bool(token and repo)

def _github_headers(token):
    return {
        "Authorization": f"Bearer {token}",
        "Accept": "application/vnd.github+json",
        "X-GitHub-Api-Version": "2022-11-28",
    }

def _escrever_bytes_atomico(caminho_arquivo, conteudo_bytes):
    pasta = os.path.dirname(caminho_arquivo)
    if pasta:
        os.makedirs(pasta, exist_ok=True)
    tmp_path = f"{caminho_arquivo}.tmp"
    with open(tmp_path, "wb") as f:
        f.write(conteudo_bytes)
    os.replace(tmp_path, caminho_arquivo)

def _enviar_bytes_github(caminho_repo, conteudo_bytes, mensagem_commit, tentativas=3):
    token, repo, branch = _github_config()
    if not token or not repo:
        return False, "GITHUB_TOKEN ou GITHUB_REPO não configurados nos Secrets."

    caminho_api = caminho_repo.replace("\\", "/").lstrip("./")
    url = f"https://api.github.com/repos/{repo}/contents/{caminho_api}"
    headers = _github_headers(token)
    session = _get_http_session()

    ultimo_erro = "Erro desconhecido"
    for tentativa in range(tentativas):
        try:
            sha_atual = None
            get_resp = session.get(url, headers=headers, params={"ref": branch}, timeout=12)
            if get_resp.status_code == 200:
                sha_atual = get_resp.json().get("sha")
            elif get_resp.status_code not in (200, 404):
                ultimo_erro = f"Erro ao consultar {caminho_api} no GitHub (HTTP {get_resp.status_code})."
                time.sleep(0.4 * (tentativa + 1))
                continue

            payload = {
                "message": mensagem_commit,
                "content": base64.b64encode(conteudo_bytes).decode("utf-8"),
                "branch": branch,
            }
            if sha_atual:
                payload["sha"] = sha_atual

            put_resp = session.put(url, headers=headers, json=payload, timeout=15)
            if put_resp.status_code in (200, 201):
                return True, "OK"

            ultimo_erro = f"Erro HTTP {put_resp.status_code} ao gravar {caminho_api}: {put_resp.text[:180]}"
            if put_resp.status_code in (409, 422):
                time.sleep(0.5 * (tentativa + 1))
                continue
            break
        except Exception as e:
            ultimo_erro = f"Falha de rede ao gravar {caminho_api} no GitHub: {e}"
            time.sleep(0.4 * (tentativa + 1))

    return False, ultimo_erro

def _ler_bytes_github_direto(caminho_repo):
    token, repo, branch = _github_config()
    if not token or not repo:
        return None, "não_configurado"

    caminho_api = caminho_repo.replace("\\", "/").lstrip("./")
    url = f"https://api.github.com/repos/{repo}/contents/{caminho_api}"
    headers = _github_headers(token)
    session = _get_http_session()

    try:
        resp = session.get(url, headers=headers, params={"ref": branch}, timeout=12)
        if resp.status_code == 200:
            data = resp.json()
            if "content" in data and data["content"]:
                return base64.b64decode(data["content"]), "ok"
            if data.get("download_url"):
                raw_resp = session.get(data["download_url"], headers=headers, timeout=12)
                if raw_resp.status_code == 200:
                    return raw_resp.content, "ok"
        elif resp.status_code == 404:
            return None, "404"
        return None, f"http_{resp.status_code}"
    except Exception as e:
        return None, f"erro_{e}"

@st.cache_data(ttl=120, show_spinner=False)
def _ler_json_github_cacheado(caminho_arquivo, repo, branch):
    conteudo_bytes, status = _ler_bytes_github_direto(caminho_arquivo)
    if status == "ok" and conteudo_bytes is not None:
        try:
            dados = json.loads(conteudo_bytes.decode("utf-8"))
            _escrever_bytes_atomico(caminho_arquivo, conteudo_bytes)
            return dados, "ok"
        except Exception:
            return None, "json_invalido"
    return None, status

def _limpar_caches_github():
    _ler_json_github_cacheado.clear()
    _baixar_imagem_github_se_faltar.clear()

def carregar_json_persistente(caminho_arquivo, padrao, forcar_github=False):
    if forcar_github:
        _ler_json_github_cacheado.clear()

    if github_ativo():
        _, repo, branch = _github_config()
        dados_gh, status = _ler_json_github_cacheado(caminho_arquivo, repo, branch)
        if status == "ok" and dados_gh is not None:
            return dados_gh

    if os.path.exists(caminho_arquivo):
        try:
            with open(caminho_arquivo, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            return padrao

    return padrao

def salvar_json_persistente(caminho_arquivo, dados, mensagem_commit):
    texto_json = json.dumps(dados, ensure_ascii=False, indent=2)
    conteudo_bytes = texto_json.encode("utf-8")
    _escrever_bytes_atomico(caminho_arquivo, conteudo_bytes)
    _ler_json_github_cacheado.clear()

    if github_ativo():
        ok, detalhe = _enviar_bytes_github(caminho_arquivo, conteudo_bytes, mensagem_commit)
        if not ok:
            alerta_erro(f"❌ ATENÇÃO: Salvo localmente, mas falhou ao gravar no GitHub ({detalhe}).")
            return False
        return True
    return True


# --- FUNÇÕES DE CARREGAMENTO E PERSISTÊNCIA ---
@st.cache_data
def carregar_planilha():
    df = pd.read_csv("clientes base atualizado 14112026.csv", sep=None, engine='python', encoding='utf-8-sig')
    df.columns = df.columns.str.strip() 
    return df

def _slug_arquivo(texto):
    limpo = re.sub(r"[^A-Za-z0-9_-]+", "_", str(texto).strip().lower()).strip("_")
    return limpo or "display"

def _normalizar_nome_comparacao(texto):
    sem_acentos = unicodedata.normalize("NFKD", str(texto or ""))
    sem_acentos = "".join(ch for ch in sem_acentos if not unicodedata.combining(ch))
    return re.sub(r"[^A-Za-z0-9]+", "", sem_acentos).upper()

@st.cache_data(ttl=300, show_spinner=False)
def _baixar_imagem_github_se_faltar(nome_base, repo, branch):
    if not github_ativo() or not nome_base:
        return None
    for pasta in ["", f"{PASTA_IMAGENS}/"]:
        for ext in [".png", ".jpg", ".jpeg", ".PNG", ".JPG", ".JPEG"]:
            caminho_repo = f"{pasta}{nome_base}{ext}"
            if os.path.exists(caminho_repo):
                return caminho_repo
            conteudo, status = _ler_bytes_github_direto(caminho_repo)
            if status == "ok" and conteudo:
                _escrever_bytes_atomico(caminho_repo, conteudo)
                return caminho_repo
    return None

def _resolver_imagem_por_codigo_royal(codigo_royal, nome_display=None):
    codigo_limpo = str(codigo_royal or "").strip().upper()
    extensoes_validas = [".png", ".jpg", ".jpeg"]
    pastas_busca = [".", PASTA_IMAGENS]
    _, repo, branch = _github_config()

    if codigo_limpo:
        for base in [codigo_limpo, os.path.join(PASTA_IMAGENS, codigo_limpo)]:
            for ext in [".png", ".jpg", ".jpeg", ".PNG", ".JPG", ".JPEG"]:
                caminho = f"{base}{ext}"
                if os.path.exists(caminho) and os.path.isfile(caminho):
                    nome_sem_ext = os.path.splitext(os.path.basename(caminho))[0].upper()
                    if nome_sem_ext == codigo_limpo:
                        return caminho

        for pasta in pastas_busca:
            if os.path.isdir(pasta):
                for arq in os.listdir(pasta):
                    caminho = os.path.join(pasta, arq)
                    if os.path.isfile(caminho):
                        nome_sem_ext, ext = os.path.splitext(arq)
                        if ext.lower() in extensoes_validas and nome_sem_ext.upper() == codigo_limpo:
                            return caminho

        img_gh = _baixar_imagem_github_se_faltar(codigo_limpo, repo, branch)
        if img_gh:
            return img_gh

    nome_norm = _normalizar_nome_comparacao(nome_display)
    if nome_norm:
        for pasta in pastas_busca:
            if os.path.isdir(pasta):
                for arq in os.listdir(pasta):
                    caminho = os.path.join(pasta, arq)
                    if os.path.isfile(caminho):
                        nome_sem_ext, ext = os.path.splitext(arq)
                        if ext.lower() in extensoes_validas and _normalizar_nome_comparacao(nome_sem_ext) == nome_norm:
                            return caminho

        img_gh_nome = _baixar_imagem_github_se_faltar(nome_norm, repo, branch)
        if img_gh_nome:
            return img_gh_nome

    return None

def _estrutura_padrao_item(nome, codigo_royal="", saldo_inicial=0, filial_inicial=None, imagem=None, data_vencimento="", grupo=""):
    saldos = {filial: 0 for filial in TODAS_FILIAIS}
    if filial_inicial in saldos:
        saldos[filial_inicial] = int(saldo_inicial)
    nome_upper = nome.strip().upper()
    royal_upper = str(codigo_royal or CODIGOS_ROYAL_PADRAO.get(nome_upper, "")).strip().upper()
    img_exata = _resolver_imagem_por_codigo_royal(royal_upper, nome_display=nome_upper)
    dt_v = _parse_data_flexivel(data_vencimento)
    venc_str = _formatar_data_br(dt_v)
    grupo_norm = _normalizar_grupo(grupo, nome_item=nome_upper, cod_mestre=royal_upper)
    return {
        "codigo_royal": royal_upper,
        "nome": nome_upper,
        "grupo": grupo_norm,
        "imagem": img_exata,
        "saldos_por_filial": saldos,
        "data_vencimento": venc_str,
        "eh_amostra": _eh_amostra(nome_upper, venc_str)
    }

def _normalizar_dados_json(dados):
    if not isinstance(dados, list):
        dados = []
    normalizados = []
    for item in dados:
        if isinstance(item, str):
            normalizados.append(_estrutura_padrao_item(item))
        elif isinstance(item, dict) and item.get("nome"):
            nome = str(item["nome"]).strip().upper()
            codigo_royal = str(item.get("codigo_royal", "") or "").strip().upper()
            if not codigo_royal and nome in CODIGOS_ROYAL_PADRAO:
                codigo_royal = CODIGOS_ROYAL_PADRAO[nome]
            saldos_originais = item.get("saldos_por_filial", {})
            saldos = {}
            for filial in TODAS_FILIAIS:
                val = saldos_originais.get(filial, 0)
                try:
                    saldos[filial] = int(val)
                except (ValueError, TypeError):
                    saldos[filial] = 0
            imagem = _resolver_imagem_por_codigo_royal(codigo_royal, nome_display=nome)
            dt_v = _parse_data_flexivel(item.get("data_vencimento", ""))
            venc_str = _formatar_data_br(dt_v)
            grupo_norm = _normalizar_grupo(item.get("grupo", ""), nome_item=nome, cod_mestre=codigo_royal)
            normalizado = {
                "codigo_royal": codigo_royal,
                "nome": nome,
                "grupo": grupo_norm,
                "imagem": imagem,
                "saldos_por_filial": saldos
            }
            if venc_str:
                normalizado["data_vencimento"] = venc_str
            if _eh_amostra(nome, venc_str, bool(item.get("eh_amostra", False))):
                normalizado["eh_amostra"] = True
            normalizados.append(normalizado)
    return normalizados

def salvar_displays_json(dados, mensagem_commit="Atualiza displays.json via Emissão Rápida"):
    return salvar_json_persistente(ARQUIVO_JSON_DISPLAYS, dados, mensagem_commit)

def salvar_imagem_upload(uploaded_file, codigo_royal, nome_display=None):
    if not uploaded_file:
        return None
    ext = os.path.splitext(uploaded_file.name)[1].lower()
    if ext not in [".png", ".jpg", ".jpeg"]:
        ext = ".png"

    codigo_limpo = str(codigo_royal or "").strip().upper()
    if codigo_limpo:
        base_nome = codigo_limpo
    else:
        nome_limpo = _normalizar_nome_comparacao(nome_display)
        if not nome_limpo:
            return None
        base_nome = nome_limpo

    os.makedirs(PASTA_IMAGENS, exist_ok=True)
    caminho = os.path.join(PASTA_IMAGENS, f"{base_nome}{ext}")
    conteudo_bytes = uploaded_file.getbuffer().tobytes()
    _escrever_bytes_atomico(caminho, conteudo_bytes)
    _baixar_imagem_github_se_faltar.clear()

    if github_ativo():
        ok, detalhe = _enviar_bytes_github(
            f"{PASTA_IMAGENS}/{base_nome}{ext}",
            conteudo_bytes,
            f"Upload imagem {base_nome}{ext}"
        )
        if not ok:
            alerta_aviso(f"⚠️ Imagem salva localmente, mas falhou upload para o GitHub: {detalhe}")

    return caminho

def carregar_e_sincronizar_displays(forcar_github=False):
    raw = carregar_json_persistente(ARQUIVO_JSON_DISPLAYS, None, forcar_github=forcar_github)
    arquivo_ja_existia = raw is not None
    dados = _normalizar_dados_json(raw if raw is not None else [])

    nomes_existentes = {item["nome"] for item in dados}
    alterado = not arquivo_ja_existia

    for nome_fixo in DISPLAYS_NO_CODIGO:
        nome_upper = nome_fixo.strip().upper()
        if nome_upper not in nomes_existentes:
            dados.append(_estrutura_padrao_item(nome_upper))
            nomes_existentes.add(nome_upper)
            alterado = True

    if os.path.exists(ARQUIVO_TXT_LEGADO):
        with open(ARQUIVO_TXT_LEGADO, "r", encoding="utf-8") as f:
            for linha in f:
                nome_txt = linha.strip().upper()
                if nome_txt and nome_txt not in nomes_existentes:
                    dados.append(_estrutura_padrao_item(nome_txt))
                    nomes_existentes.add(nome_txt)
                    alterado = True

    if alterado:
        salvar_displays_json(dados, "Inicializa/sincroniza displays.json")

    return dados

def limpar_itens_totalmente_zerados():
    """Remove do displays.json apenas itens que estão com saldo 0 em TODAS as filiais."""
    dados = carregar_e_sincronizar_displays(forcar_github=True)
    mantidos = []
    removidos = []
    for item in dados:
        saldos = item.get("saldos_por_filial", {})
        soma_saldos = sum(int(saldos.get(fl, 0)) for fl in TODAS_FILIAIS)
        if soma_saldos > 0:
            mantidos.append(item)
        else:
            removidos.append(item.get("nome", ""))
    if not removidos:
        return True, []
    ok = salvar_displays_json(mantidos, f"Remove {len(removidos)} item(ns) com saldo zero em todas as filiais")
    return ok, removidos

def excluir_display_json(nome_display, observacao=""):
    dados = carregar_e_sincronizar_displays(forcar_github=True)
    nome_upper = str(nome_display or "").strip().upper()
    item_removido = next((it for it in dados if it["nome"] == nome_upper), None)
    if not item_removido:
        return False, None

    novos_dados = [it for it in dados if it["nome"] != nome_upper]
    ok = salvar_displays_json(novos_dados, f"Exclui display/amostra: {nome_upper}")
    if ok:
        data_hora_agora = agora_br().strftime("%d/%m/%Y %H:%M")
        saldos_rem = item_removido.get("saldos_por_filial", {})
        registros_exc = []
        for fl in TODAS_FILIAIS:
            s_ant = int(saldos_rem.get(fl, 0))
            if s_ant != 0 or fl == TODAS_FILIAIS[0]:
                registros_exc.append({
                    "data_hora": data_hora_agora,
                    "tipo_operacao": "Exclusão de Item",
                    "codigo_royal": item_removido.get("codigo_royal", ""),
                    "display": nome_upper,
                    "grupo": item_removido.get("grupo", "Geral"),
                    "filial": fl,
                    "saldo_anterior": s_ant,
                    "diferenca": -s_ant,
                    "saldo_novo": 0,
                    "observacao": observacao.strip() or "Item excluído do cadastro"
                })
        if registros_exc:
            registrar_movimentacoes_entrada_em_lote(registros_exc, f"Registra exclusão: {nome_upper}")
    return ok, item_removido


# --- HISTÓRICO DE ENTRADAS E AJUSTES DE ESTOQUE ---
def carregar_entradas_json(forcar_github=False):
    dados = carregar_json_persistente(ARQUIVO_JSON_ENTRADAS, None, forcar_github=forcar_github)
    if dados is None:
        salvar_json_persistente(ARQUIVO_JSON_ENTRADAS, [], "Inicializa entradas_displays.json")
        return []
    return dados if isinstance(dados, list) else []

def registrar_movimentacoes_entrada_em_lote(lista_registros, mensagem_commit="Registra entrada/ajuste de estoque"):
    if not lista_registros:
        return True
    entradas = carregar_entradas_json(forcar_github=True)
    entradas.extend(lista_registros)
    return salvar_json_persistente(ARQUIVO_JSON_ENTRADAS, entradas, mensagem_commit)


# --- NOTAS FISCAIS DE ENTRADA (notas_fiscais.json) ---
def carregar_notas_json(forcar_github=False):
    dados = carregar_json_persistente(ARQUIVO_JSON_NOTAS, None, forcar_github=forcar_github)
    if dados is None:
        salvar_json_persistente(ARQUIVO_JSON_NOTAS, [], "Inicializa notas_fiscais.json")
        return []
    return dados if isinstance(dados, list) else []

def finalizar_nota_fiscal_entrada(numero_nota, filial, data_nf_str, itens_nota, observacao="", chave_nfe=""):
    """
    Lança os itens da nota SOMENTE na filial selecionada, atualiza/cria no displays.json,
    registra em entradas_displays.json e salva em notas_fiscais.json.
    """
    dados = carregar_e_sincronizar_displays(forcar_github=True)
    notas = carregar_notas_json(forcar_github=True)
    data_hora_reg = agora_br().strftime("%d/%m/%Y %H:%M")
    nota_limpa = str(numero_nota or "").strip().upper()
    obs_limpa = str(observacao or "").strip()
    chave_limpa = re.sub(r"\D+", "", str(chave_nfe or ""))

    mapa_itens = {item["nome"]: item for item in dados}
    registros_entrada = []
    itens_normalizados = []
    grupos_presentes = []
    total_qtd_nota = 0

    for row in itens_nota:
        mat_nome = str(row.get("material_lote", "") or "").strip().upper()
        cod_mestre = str(row.get("cod_mestre", "") or "").strip().upper()
        forn = str(row.get("forn", "") or "").strip().upper()
        grupo_item = _normalizar_grupo(row.get("grupo", ""), nome_item=mat_nome, cod_mestre=cod_mestre, forn=forn)
        qtd = int(row.get("qtd", 0))
        dt_v_obj = _parse_data_flexivel(row.get("data_vencimento", ""))
        venc_str = _formatar_data_br(dt_v_obj)
        if not mat_nome or qtd <= 0:
            continue

        total_qtd_nota += qtd
        if grupo_item not in grupos_presentes:
            grupos_presentes.append(grupo_item)

        item_nf_dict = {
            "material_lote": mat_nome,
            "cod_mestre": cod_mestre,
            "forn": forn,
            "grupo": grupo_item,
            "qtd": qtd
        }
        if venc_str:
            item_nf_dict["data_vencimento"] = venc_str
        if _eh_amostra(mat_nome, venc_str):
            item_nf_dict["eh_amostra"] = True
        itens_normalizados.append(item_nf_dict)

        if mat_nome in mapa_itens:
            item_obj = mapa_itens[mat_nome]
            if cod_mestre and not item_obj.get("codigo_royal"):
                item_obj["codigo_royal"] = cod_mestre
            item_obj["grupo"] = grupo_item
            item_obj["imagem"] = _resolver_imagem_por_codigo_royal(item_obj.get("codigo_royal", ""), nome_display=mat_nome)
            saldos_obj = item_obj.setdefault("saldos_por_filial", {f: 0 for f in TODAS_FILIAIS})
            for fl in TODAS_FILIAIS:
                saldos_obj.setdefault(fl, 0)
            saldo_ant = int(saldos_obj.get(filial, 0))
            saldo_novo = saldo_ant + qtd
            saldos_obj[filial] = saldo_novo
            if venc_str:
                item_obj["data_vencimento"] = venc_str
            if _eh_amostra(mat_nome, venc_str, bool(item_obj.get("eh_amostra", False))):
                item_obj["eh_amostra"] = True
        else:
            novo_item = _estrutura_padrao_item(
                mat_nome,
                codigo_royal=cod_mestre,
                saldo_inicial=qtd,
                filial_inicial=filial,
                data_vencimento=venc_str,
                grupo=grupo_item
            )
            dados.append(novo_item)
            mapa_itens[mat_nome] = novo_item
            saldo_ant = 0
            saldo_novo = qtd

        partes_obs = [f"Grupo: {grupo_item}", f"NF {nota_limpa}"]
        if forn:
            partes_obs.append(f"Forn: {forn}")
        if venc_str:
            partes_obs.append(f"Venc: {venc_str}")
        if obs_limpa:
            partes_obs.append(obs_limpa)

        reg_ent = {
            "data_hora": f"{data_nf_str} {agora_br().strftime('%H:%M')}",
            "tipo_operacao": f"Entrada NF {nota_limpa}",
            "codigo_royal": cod_mestre or mapa_itens[mat_nome].get("codigo_royal", ""),
            "display": mat_nome,
            "grupo": grupo_item,
            "filial": filial,
            "saldo_anterior": saldo_ant,
            "diferenca": qtd,
            "saldo_novo": saldo_novo,
            "observacao": " | ".join(partes_obs)
        }
        if venc_str:
            reg_ent["data_vencimento"] = venc_str
        if _eh_amostra(mat_nome, venc_str):
            reg_ent["eh_amostra"] = True
        registros_entrada.append(reg_ent)

    if not itens_normalizados:
        return False, "Nenhum item válido para lançar na nota."

    registro_nf = {
        "data_hora_registro": data_hora_reg,
        "data": data_nf_str,
        "nota": nota_limpa,
        "filial": filial,
        "grupo": ", ".join(grupos_presentes) if grupos_presentes else "Geral",
        "total_qtd": total_qtd_nota,
        "qtd_itens": len(itens_normalizados),
        "observacao": obs_limpa,
        "itens": itens_normalizados
    }
    if chave_limpa:
        registro_nf["chave_nfe"] = chave_limpa

    notas.append(registro_nf)

    ok_disp = salvar_displays_json(dados, f"Entrada NF {nota_limpa} - {filial}")
    ok_entradas = registrar_movimentacoes_entrada_em_lote(registros_entrada, f"Registra itens NF {nota_limpa} ({filial})")
    ok_notas = salvar_json_persistente(ARQUIVO_JSON_NOTAS, notas, f"Registra NF {nota_limpa} - {filial}")

    if ok_disp and ok_entradas and ok_notas:
        return True, f"NF {nota_limpa} salva em {filial} ({len(itens_normalizados)} item(ns), total {total_qtd_nota} un.)!"
    return False, "A nota foi processada localmente, mas houve alerta ao gravar no GitHub."

def estornar_e_excluir_nota_fiscal(indice_na_lista, observacao_estorno=""):
    """
    Apaga a nota de notas_fiscais.json e estorna o lançamento SOMENTE na filial da nota,
    respeitando o saldo anterior registrado na última entrada/ajuste daquela filial quando disponível.
    """
    dados = carregar_e_sincronizar_displays(forcar_github=True)
    notas = carregar_notas_json(forcar_github=True)
    entradas = carregar_entradas_json(forcar_github=True)

    if not (0 <= indice_na_lista < len(notas)):
        return False, "Nota não encontrada para exclusão."

    nota_removida = notas.pop(indice_na_lista)
    filial_nf = str(nota_removida.get("filial", "") or "").strip()
    num_nf = str(nota_removida.get("nota", "") or "").strip()
    data_hora_agora = agora_br().strftime("%d/%m/%Y %H:%M")
    obs_limpa = str(observacao_estorno or "").strip() or "Nota apagada / não recebida"

    mapa_itens = {item["nome"]: item for item in dados}
    resumo_estornos = []

    for it_n in nota_removida.get("itens", []):
        mat_nome = str(it_n.get("material_lote", "") or "").strip().upper()
        qtd_nf = int(it_n.get("qtd", 0))
        cod_mestre = str(it_n.get("cod_mestre", "") or "").strip().upper()
        grupo_it = _normalizar_grupo(it_n.get("grupo", ""), nome_item=mat_nome, cod_mestre=cod_mestre, forn=it_n.get("forn", ""))

        if mat_nome in mapa_itens and filial_nf in TODAS_FILIAIS:
            item_obj = mapa_itens[mat_nome]
            saldos_obj = item_obj.setdefault("saldos_por_filial", {f: 0 for f in TODAS_FILIAIS})
            for fl in TODAS_FILIAIS:
                saldos_obj.setdefault(fl, 0)

            saldo_atual_fl = int(saldos_obj.get(filial_nf, 0))

            if saldo_atual_fl >= qtd_nf:
                saldo_novo_fl = saldo_atual_fl - qtd_nf
            else:
                saldo_ant_reg = None
                for reg in reversed(entradas):
                    if (
                        str(reg.get("display", "")).strip().upper() == mat_nome
                        and str(reg.get("filial", "")).strip() == filial_nf
                        and str(reg.get("tipo_operacao", "")).strip().upper() == f"ENTRADA NF {num_nf.upper()}"
                    ):
                        if "saldo_anterior" in reg:
                            saldo_ant_reg = int(reg["saldo_anterior"])
                        break
                saldo_novo_fl = saldo_ant_reg if saldo_ant_reg is not None else 0

            saldos_obj[filial_nf] = saldo_novo_fl
            diferenca_real = saldo_novo_fl - saldo_atual_fl
            resumo_estornos.append(f"{mat_nome} ({filial_nf}): {saldo_atual_fl} -> {saldo_novo_fl}")

            entradas.append({
                "data_hora": data_hora_agora,
                "tipo_operacao": f"Estorno NF {num_nf}",
                "codigo_royal": cod_mestre or item_obj.get("codigo_royal", ""),
                "display": mat_nome,
                "grupo": item_obj.get("grupo", grupo_it),
                "filial": filial_nf,
                "saldo_anterior": saldo_atual_fl,
                "diferenca": diferenca_real,
                "saldo_novo": saldo_novo_fl,
                "observacao": f"Estorno NF {num_nf} | {obs_limpa}"
            })

    ok_disp = salvar_displays_json(dados, f"Estorna estoque da NF {num_nf} ({filial_nf})")
    ok_ent = salvar_json_persistente(ARQUIVO_JSON_ENTRADAS, entradas, f"Registra estorno NF {num_nf}")
    ok_notas = salvar_json_persistente(ARQUIVO_JSON_NOTAS, notas, f"Apaga NF {num_nf} ({filial_nf})")

    if ok_disp and ok_ent and ok_notas:
        detalhe = (" — " + " | ".join(resumo_estornos)) if resumo_estornos else ""
        return True, f"NF {num_nf} apagada e estornada em {filial_nf}{detalhe}."
    return False, "A nota foi removida localmente, mas houve alerta ao gravar no GitHub."

def upsert_display_json(codigo_royal, nome_display, filial, saldo, caminho_imagem=None, observacao="", data_vencimento=None, grupo=""):
    dados = carregar_e_sincronizar_displays(forcar_github=True)
    nome_upper = nome_display.strip().upper()
    royal_upper = str(codigo_royal or "").strip().upper()
    saldo_int = max(0, int(saldo))
    data_hora_agora = agora_br().strftime("%d/%m/%Y %H:%M")
    dt_v = _parse_data_flexivel(data_vencimento)
    venc_str = _formatar_data_br(dt_v)
    amostra_flag = _eh_amostra(nome_upper, venc_str)
    grupo_norm = _normalizar_grupo(grupo, nome_item=nome_upper, cod_mestre=royal_upper)

    for item in dados:
        if item["nome"] == nome_upper:
            if royal_upper:
                item["codigo_royal"] = royal_upper
            if grupo:
                item["grupo"] = grupo_norm
            item["imagem"] = _resolver_imagem_por_codigo_royal(item["codigo_royal"], nome_display=nome_upper)
            saldos_obj = item.setdefault("saldos_por_filial", {f: 0 for f in TODAS_FILIAIS})
            for fl in TODAS_FILIAIS:
                saldos_obj.setdefault(fl, 0)
            saldo_anterior = int(saldos_obj.get(filial, 0))
            saldos_obj[filial] = saldo_int
            if venc_str:
                item["data_vencimento"] = venc_str
            if amostra_flag or item.get("eh_amostra"):
                item["eh_amostra"] = True

            ok = salvar_displays_json(dados, f"Atualiza display {nome_upper} ({filial})")
            if ok:
                obs_final = f"Grupo: {item.get('grupo', grupo_norm)}" + (f" | {observacao.strip()}" if observacao.strip() else "") + (f" | Venc: {venc_str}" if venc_str else "")
                registrar_movimentacoes_entrada_em_lote([{
                    "data_hora": data_hora_agora,
                    "tipo_operacao": "Cadastro / Ajuste Exato (=)",
                    "codigo_royal": item.get("codigo_royal", ""),
                    "display": nome_upper,
                    "grupo": item.get("grupo", grupo_norm),
                    "filial": filial,
                    "saldo_anterior": saldo_anterior,
                    "diferenca": saldo_int - saldo_anterior,
                    "saldo_novo": saldo_int,
                    "observacao": obs_final
                }], f"Registra ajuste cadastro {nome_upper} ({filial})")
            return "atualizado", ok

    novo_item = _estrutura_padrao_item(
        nome_upper,
        codigo_royal=royal_upper,
        saldo_inicial=saldo_int,
        filial_inicial=filial,
        imagem=caminho_imagem,
        data_vencimento=venc_str,
        grupo=grupo_norm
    )
    dados.append(novo_item)
    ok = salvar_displays_json(dados, f"Cadastra novo display {nome_upper}")
    if ok:
        obs_final = f"Grupo: {grupo_norm}" + (f" | {observacao.strip()}" if observacao.strip() else "") + (f" | Venc: {venc_str}" if venc_str else "")
        registrar_movimentacoes_entrada_em_lote([{
            "data_hora": data_hora_agora,
            "tipo_operacao": "Novo Cadastro",
            "codigo_royal": novo_item.get("codigo_royal", ""),
            "display": nome_upper,
            "grupo": grupo_norm,
            "filial": filial,
            "saldo_anterior": 0,
            "diferenca": saldo_int,
            "saldo_novo": saldo_int,
            "observacao": obs_final
        }], f"Registra novo cadastro {nome_upper}")
    return "criado", ok

def atualizar_estoque_existente(nome_display, filial, novo_saldo=None, acrescimo=None, novo_codigo_royal=None, caminho_imagem=None, observacao="", tipo_operacao_label="Ajuste de Estoque", data_vencimento=None, novo_grupo=""):
    dados = carregar_e_sincronizar_displays(forcar_github=True)
    data_hora_agora = agora_br().strftime("%d/%m/%Y %H:%M")
    dt_v = _parse_data_flexivel(data_vencimento)
    venc_str = _formatar_data_br(dt_v)

    for item in dados:
        if item["nome"] == nome_display:
            if novo_codigo_royal is not None and novo_codigo_royal.strip():
                item["codigo_royal"] = novo_codigo_royal.strip().upper()
            if novo_grupo:
                item["grupo"] = _normalizar_grupo(novo_grupo, nome_item=item.get("nome", ""), cod_mestre=item.get("codigo_royal", ""))
            item["imagem"] = _resolver_imagem_por_codigo_royal(item.get("codigo_royal", ""), nome_display=item.get("nome", ""))
            saldos_obj = item.setdefault("saldos_por_filial", {f: 0 for f in TODAS_FILIAIS})
            for fl in TODAS_FILIAIS:
                saldos_obj.setdefault(fl, 0)
            saldo_atual = int(saldos_obj.get(filial, 0))
            if acrescimo is not None:
                saldo_final = max(0, saldo_atual + int(acrescimo))
            elif novo_saldo is not None:
                saldo_final = max(0, int(novo_saldo))
            else:
                saldo_final = saldo_atual

            saldos_obj[filial] = saldo_final
            if venc_str:
                item["data_vencimento"] = venc_str
            if _eh_amostra(item.get("nome", ""), venc_str or item.get("data_vencimento", ""), bool(item.get("eh_amostra", False))):
                item["eh_amostra"] = True

            ok = salvar_displays_json(dados, f"Ajuste de estoque: {nome_display} ({filial})")
            if ok:
                grupo_atual = item.get("grupo", "Geral")
                obs_final = f"Grupo: {grupo_atual}" + (f" | {observacao.strip()}" if observacao.strip() else "") + (f" | Venc: {venc_str}" if venc_str else "")
                registrar_movimentacoes_entrada_em_lote([{
                    "data_hora": data_hora_agora,
                    "tipo_operacao": tipo_operacao_label,
                    "codigo_royal": item.get("codigo_royal", ""),
                    "display": nome_display,
                    "grupo": grupo_atual,
                    "filial": filial,
                    "saldo_anterior": saldo_atual,
                    "diferenca": saldo_final - saldo_atual,
                    "saldo_novo": saldo_final,
                    "observacao": obs_final
                }], f"Registra {tipo_operacao_label}: {nome_display} ({filial})")
            return ok
    return False

def atualizar_saldos_multiplas_filiais(nome_display, valores_por_filial, modo="somar", observacao=""):
    dados = carregar_e_sincronizar_displays(forcar_github=True)
    alteracoes = []
    registros_mov = []
    data_hora_agora = agora_br().strftime("%d/%m/%Y %H:%M")

    for item in dados:
        if item["nome"] == nome_display:
            saldos = item.setdefault("saldos_por_filial", {f: 0 for f in TODAS_FILIAIS})
            for fl in TODAS_FILIAIS:
                saldos.setdefault(fl, 0)
            royal_item = item.get("codigo_royal", "")
            grupo_item = item.get("grupo", "Geral")
            for filial, val in valores_por_filial.items():
                if val is None:
                    continue
                atual = int(saldos.get(filial, 0))
                if modo == "somar":
                    if int(val) == 0:
                        continue
                    novo = max(0, atual + int(val))
                    tipo_op = "Entrada em Lote (+)"
                else:
                    novo = max(0, int(val))
                    tipo_op = "Saldo Exato em Lote (=)"

                saldos[filial] = novo
                alteracoes.append(f"{filial}: {atual} -> {novo}")
                registros_mov.append({
                    "data_hora": data_hora_agora,
                    "tipo_operacao": tipo_op,
                    "codigo_royal": royal_item,
                    "display": nome_display,
                    "grupo": grupo_item,
                    "filial": filial,
                    "saldo_anterior": atual,
                    "diferenca": novo - atual,
                    "saldo_novo": novo,
                    "observacao": observacao.strip()
                })

            if alteracoes:
                ok = salvar_displays_json(dados, f"Atualiza saldos em lote: {nome_display}")
                if ok and registros_mov:
                    registrar_movimentacoes_entrada_em_lote(
                        registros_mov,
                        f"Registra movimentação em lote: {nome_display}"
                    )
                return ok, alteracoes
            return True, alteracoes
    return False, alteracoes

def _parse_valor_opcional_enter(texto_val):
    txt = str(texto_val or "").strip()
    if txt == "":
        return None
    if txt.lstrip("-").isdigit():
        return int(txt)
    return None

def processar_envio_real_em_lote(itens_solicitados, filial_selecionada, data_hora, id_recibo, codigo_cliente, nome_cliente, observacao):
    dados = carregar_e_sincronizar_displays(forcar_github=True)
    saidas = carregar_saidas_json(forcar_github=True)
    resumo_saldos = []

    for it in itens_solicitados:
        nome_disp = it["nome"]
        qtd = int(it["quantidade"])
        novo_saldo = 0

        for item in dados:
            if item["nome"] == nome_disp:
                saldos_obj = item.setdefault("saldos_por_filial", {f: 0 for f in TODAS_FILIAIS})
                saldo_atual = int(saldos_obj.get(filial_selecionada, 0))
                novo_saldo = max(0, saldo_atual - qtd)
                saldos_obj[filial_selecionada] = novo_saldo
                break

        resumo_saldos.append(f"{nome_disp}: saldo {novo_saldo}")
        saidas.append({
            "data_hora": data_hora,
            "id_recibo": id_recibo,
            "codigo_royal": it["codigo_royal"],
            "display": nome_disp,
            "grupo": it.get("grupo", "Geral"),
            "quantidade": qtd,
            "filial": filial_selecionada,
            "codigo_cliente": int(codigo_cliente),
            "nome_cliente": nome_cliente,
            "observacao": observacao.strip()
        })

    ok_disp = salvar_displays_json(dados, f"Baixa estoque recibo {id_recibo} ({filial_selecionada})")
    ok_saidas = salvar_json_persistente(
        ARQUIVO_JSON_SAIDAS,
        saidas,
        f"Registra saída recibo {id_recibo} - {nome_cliente}"
    )
    return ok_disp and ok_saidas, resumo_saldos

def obter_item_display(dados_displays, nome_display):
    for item in dados_displays:
        if item["nome"] == nome_display:
            return item
    return None

def obter_saldo_display(dados_displays, nome_display, filial):
    item = obter_item_display(dados_displays, nome_display)
    if item:
        return int(item.get("saldos_por_filial", {}).get(filial, 0))
    return 0

def carregar_saidas_json(forcar_github=False):
    dados = carregar_json_persistente(ARQUIVO_JSON_SAIDAS, None, forcar_github=forcar_github)
    if dados is None:
        salvar_json_persistente(ARQUIVO_JSON_SAIDAS, [], "Inicializa saidas_displays.json")
        return []
    return dados if isinstance(dados, list) else []


# --- HELPERS DE FILTRO POR DATA E EXPORTAÇÃO ---
def _filtrar_dataframe_por_periodo(df, data_ini, data_fim, coluna_data="data_hora"):
    if df.empty or coluna_data not in df.columns:
        return df
    datas_parse = pd.to_datetime(df[coluna_data], format="%d/%m/%Y %H:%M", errors="coerce").dt.date
    mask = pd.Series(True, index=df.index)
    if data_ini is not None:
        mask &= datas_parse.isna() | (datas_parse >= data_ini)
    if data_fim is not None:
        mask &= datas_parse.isna() | (datas_parse <= data_fim)
    return df[mask]

def _renderizar_botoes_exportacao(df_export, prefixo_arquivo, key_prefix):
    if df_export.empty:
        return
    ts = agora_br().strftime("%Y%m%d_%H%M")
    csv_bytes = df_export.to_csv(index=False, sep=";", encoding="utf-8-sig").encode("utf-8-sig")

    col_exp1, col_exp2 = st.columns(2)
    with col_exp1:
        st.download_button(
            label="📥 Baixar CSV (Excel)",
            data=csv_bytes,
            file_name=f"{prefixo_arquivo}_{ts}.csv",
            mime="text/csv",
            use_container_width=True,
            key=f"{key_prefix}_csv"
        )
    with col_exp2:
        try:
            buffer_xlsx = io.BytesIO()
            with pd.ExcelWriter(buffer_xlsx, engine="openpyxl") as writer:
                df_export.to_excel(writer, index=False, sheet_name="Historico")
            st.download_button(
                label="📊 Baixar Planilha (.xlsx)",
                data=buffer_xlsx.getvalue(),
                file_name=f"{prefixo_arquivo}_{ts}.xlsx",
                mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                use_container_width=True,
                key=f"{key_prefix}_xlsx"
            )
        except Exception:
            pass


# --- PRESETS DE TEXTO DO E-MAIL ---
def presets_padrao():
    return [
        {
            "titulo": "Envio padrão com a carga",
            "texto": (
                "Por favor, quando possível, vai ter um pedido para este cliente:\n"
                "<b>{codigo} - {cliente}</b>\n"
                "<b>Endereço de Entrega:</b> {endereco}\n\n"
                "Poderia enviar os itens abaixo com a carga por favor?\n"
                "{itens}"
            )
        },
        {
            "titulo": "Envio urgente / prioridade na rota",
            "texto": (
                "Por favor, atenção especial para este cliente:\n"
                "<b>{codigo} - {cliente}</b>\n"
                "<b>Endereço de Entrega:</b> {endereco}\n\n"
                "Solicitamos o envio prioritário dos materiais abaixo com a carga:\n"
                "{itens}"
            )
        }
    ]

def carregar_presets_json(forcar_github=False):
    dados = carregar_json_persistente(ARQUIVO_JSON_PRESETS, None, forcar_github=forcar_github)
    if dados is None:
        padrao = presets_padrao()
        salvar_presets_json(padrao, "Inicializa presets_email.json")
        return padrao
    if isinstance(dados, list) and dados:
        return [
            {"titulo": str(p.get("titulo", "")).strip(), "texto": str(p.get("texto", ""))}
            for p in dados if str(p.get("titulo", "")).strip()
        ] or presets_padrao()
    return presets_padrao()

def salvar_presets_json(presets, mensagem_commit="Atualiza presets_email.json"):
    return salvar_json_persistente(ARQUIVO_JSON_PRESETS, presets, mensagem_commit)

def upsert_preset_json(titulo, texto):
    presets = carregar_presets_json(forcar_github=True)
    titulo_limpo = titulo.strip()
    for p in presets:
        if p["titulo"].lower() == titulo_limpo.lower():
            p["titulo"] = titulo_limpo
            p["texto"] = texto
            ok = salvar_presets_json(presets, f"Atualiza preset: {titulo_limpo}")
            return "atualizado", ok
    presets.append({"titulo": titulo_limpo, "texto": texto})
    ok = salvar_presets_json(presets, f"Cria preset: {titulo_limpo}")
    return "criado", ok

def montar_corpo_email(preset_texto, saudacao, nome_cliente, codigo_cliente, endereco_completo, filial, itens_solicitados, observacao="", is_test=False):
    linhas_itens = []
    for it in itens_solicitados:
        royal_info = f" [Cód. Royal: <b>{it['codigo_royal']}</b>]" if it.get("codigo_royal") else ""
        linhas_itens.append(f"• <b>{it['quantidade']}x</b> {it['nome']}{royal_info}")
    bloco_itens_html = "<br>".join(linhas_itens)

    corpo_custom = preset_texto or ""
    substituicoes = {
        "{saudacao}": saudacao,
        "{cliente}": nome_cliente,
        "{codigo}": str(codigo_cliente),
        "{endereco}": endereco_completo,
        "{filial}": filial,
        "{itens}": bloco_itens_html,
        "{observacao}": observacao.strip()
    }
    tem_marcador_itens = "{itens}" in corpo_custom
    for chave, valor in substituicoes.items():
        corpo_custom = corpo_custom.replace(chave, valor)

    corpo_html = corpo_custom.replace("\n", "<br>")
    if not tem_marcador_itens and bloco_itens_html:
        corpo_html += f"<br><br><b>Materiais solicitados:</b><br>{bloco_itens_html}"

    html = """<html><body style="font-family: Arial, sans-serif; color: #333; line-height: 1.5;">"""

    if is_test:
        html += """
        <div style="background-color: #ffebee; border: 2px solid #b71c1c; padding: 15px; border-radius: 8px; text-align: center; margin-bottom: 20px;">
            <h2 style="color: #b71c1c; margin: 0;">⚠️ TESTE DE SISTEMA ⚠️</h2>
            <p style="color: #b71c1c; font-weight: bold; margin: 10px 0 0 0;">POR FAVOR, NÃO ENVIE NENHUM MATERIAL. ESTE É APENAS UM TESTE.</p>
        </div>
        """

    if "{saudacao}" not in (preset_texto or ""):
        html += f"<p>{saudacao},<br><br>{corpo_html}</p>"
    else:
        html += f"<p>{corpo_html}</p>"

    if observacao.strip() and "{observacao}" not in (preset_texto or ""):
        html += f"<p style='color: #D32F2F; font-weight: bold; border-left: 4px solid #D32F2F; padding-left: 10px;'>⚠️ Observação: {observacao.strip()}</p>"

    html += "<p>Obrigado!</p>"

    imagens_anexar = []
    vistos_cid = set()
    for idx, it in enumerate(itens_solicitados):
        img_path = _resolver_imagem_por_codigo_royal(it.get("codigo_royal"), nome_display=it.get("nome"))
        if img_path and os.path.exists(img_path):
            cid = f"img_item_{idx}_{_slug_arquivo(it.get('codigo_royal', it['nome']))}"
            if cid not in vistos_cid:
                vistos_cid.add(cid)
                imagens_anexar.append((cid, it["nome"], img_path))

    if imagens_anexar:
        html += "<br><p><b>Fotos dos materiais:</b></p>"
        for cid, nome_it, _ in imagens_anexar:
            html += (
                f'<div style="margin-bottom: 10px;">'
                f'<span style="font-size: 13px; font-weight: bold;">{nome_it}</span><br>'
                f'<img src="cid:{cid}" style="max-width: 250px; border-radius: 8px; border: 1px solid #ccc;">'
                f'</div>'
            )

    html += "</body></html>"
    return html, imagens_anexar


# --- FUNÇÃO DE ENVIO DE E-MAIL ---
def enviar_email_gmail(destinatarios, cc_list, assunto, nome_cliente, codigo_cliente, endereco_completo, filial, caminho_pdf, itens_solicitados, preset_texto="", observacao="", is_test=False):
    try:
        remetente = st.secrets["EMAIL_REMETENTE"]
        senha = st.secrets["SENHA_REMETENTE"]
        
        msg = MIMEMultipart('related')
        msg['From'] = remetente
        msg['To'] = ", ".join(destinatarios)
        if cc_list:
            msg['Cc'] = ", ".join(cc_list)
            
        if is_test:
            assunto = "[TESTE DO SISTEMA - IGNORAR] " + assunto
            
        msg['Subject'] = assunto
        
        msg_alt = MIMEMultipart('alternative')
        msg.attach(msg_alt)
        
        hora_atual = agora_br().hour
        saudacao = "Bom dia" if hora_atual < 12 else ("Boa tarde" if hora_atual < 18 else "Boa noite")

        html, imagens_anexar = montar_corpo_email(
            preset_texto=preset_texto,
            saudacao=saudacao,
            nome_cliente=nome_cliente,
            codigo_cliente=codigo_cliente,
            endereco_completo=endereco_completo,
            filial=filial,
            itens_solicitados=itens_solicitados,
            observacao=observacao,
            is_test=is_test
        )
        msg_alt.attach(MIMEText(html, 'html'))

        for cid, _, img_path in imagens_anexar:
            with open(img_path, 'rb') as img_file:
                img_mime = MIMEImage(img_file.read())
                img_mime.add_header('Content-ID', f'<{cid}>')
                img_mime.add_header('Content-Disposition', 'inline')
                msg.attach(img_mime)
        
        with open(caminho_pdf, "rb") as f:
            part = MIMEBase("application", "octet-stream")
            part.set_payload(f.read())
        encoders.encode_base64(part)
        part.add_header('Content-Disposition', f'attachment; filename="{os.path.basename(caminho_pdf)}"')
        msg.attach(part)
        
        todos_destinatarios = destinatarios.copy()
        if cc_list:
            todos_destinatarios.extend(cc_list)
            
        server = smtplib.SMTP('smtp.gmail.com', 587)
        server.starttls()
        server.login(remetente, senha)
        server.sendmail(remetente, todos_destinatarios, msg.as_string())
        server.quit()
        return True
    except Exception as e:
        alerta_erro(f"❌ Erro ao enviar: {e}")
        return False


# --- 2. GERADOR DO PDF ---
class ReciboPDF(FPDF):
    def criar_via(self, via, cliente, id_recibo, data_hora, filial, itens_solicitados):
        y_start = self.get_y()
        
        caminho_logo = None
        if os.path.exists("logo.png"): caminho_logo = "logo.png"
        elif os.path.exists("logo.jpg"): caminho_logo = "logo.jpg"
        elif os.path.exists("logo.jpeg"): caminho_logo = "logo.jpeg"
        
        if caminho_logo:
            self.image(caminho_logo, x=10, y=y_start, w=35)
            
        self.set_xy(50, y_start)
        self.set_font('Arial', 'B', 16)
        self.cell(0, 7, 'MINASSAL - DISTRIBUIDORA', ln=1)
        
        self.set_x(50)
        self.set_font('Arial', 'B', 10)
        self.set_text_color(100, 100, 100)
        self.cell(0, 5, 'DESDE 1986', ln=1)
        
        self.set_x(50)
        self.set_font('Arial', '', 11)
        self.set_text_color(0, 0, 0)
        self.cell(0, 6, f'Recibo de Material | ID: {id_recibo}', ln=1)
        
        y_atual = self.get_y()
        y_apos_logo = y_start + 25 
        if y_atual < y_apos_logo:
            self.set_y(y_apos_logo)
        else:
            self.ln(2)
        
        self.set_font('Arial', 'B', 12)
        self.set_fill_color(220, 220, 220)
        self.cell(0, 8, via, ln=1, align='C', fill=True)
        self.ln(4)
        
        nome = str(cliente['NOME']).strip().encode('latin-1', 'replace').decode('latin-1')
        endereco = str(cliente['ENDEREÇO']).strip().encode('latin-1', 'replace').decode('latin-1')
        bairro = str(cliente['BAIRRO']).strip().encode('latin-1', 'replace').decode('latin-1')
        cidade = str(cliente['CIDADE']).strip().encode('latin-1', 'replace').decode('latin-1')
        uf = str(cliente['UF']).strip()
        codigo = str(cliente['CÓDIGO']).strip()
        filial_formatada = filial.encode('latin-1', 'replace').decode('latin-1')
        end_completo = f'{endereco} - Bairro: {bairro} - {cidade}/{uf}'
        
        self.set_x(10)
        self.set_font('Arial', 'B', 10)
        self.cell(20, 6, 'CLIENTE:', ln=0)
        self.set_font('Arial', '', 10)
        self.cell(0, 6, f'{codigo} - {nome}', ln=1)
        
        self.set_x(10)
        self.set_font('Arial', 'B', 10)
        self.cell(24, 6, 'ENDERECO:', ln=0)
        self.set_font('Arial', '', 10)
        self.multi_cell(0, 6, end_completo)
        
        self.set_x(10)
        self.set_font('Arial', 'B', 10)
        self.cell(12, 6, 'DATA:', ln=0)
        self.set_font('Arial', '', 10)
        self.cell(40, 6, f'{data_hora}', ln=0)
        
        self.set_font('Arial', 'B', 10)
        self.cell(16, 6, 'FILIAL:', ln=0)
        self.set_font('Arial', '', 10)
        self.cell(0, 6, f'{filial_formatada}', ln=1)
        
        self.ln(6)
        
        self.set_x(10)
        self.set_font('Arial', 'B', 10)
        self.set_fill_color(200, 200, 200)
        self.cell(160, 8, ' MATERIAL', border=1, fill=True)
        self.cell(30, 8, 'QTD', border=1, ln=1, align='C', fill=True)
        
        self.set_font('Arial', 'B', 10)
        for it in itens_solicitados:
            royal_txt = f" [{it['codigo_royal']}]" if it.get("codigo_royal") else ""
            descricao_item = f" {it['nome']}{royal_txt}".encode('latin-1', 'replace').decode('latin-1')
            self.set_x(10)
            self.cell(160, 9, descricao_item, border=1)
            self.cell(30, 9, f"{int(it['quantidade'])}", border=1, ln=1, align='C')
        
        self.ln(18)
            
        y_ass = self.get_y()
        self.set_y(y_ass)
        self.set_x(10)
        
        self.set_font('Arial', '', 10)
        self.cell(85, 5, '______________________________________', align='C', ln=0)
        self.cell(20, 5, '', ln=0)
        self.cell(85, 5, '______________________________________', align='C', ln=1)
        
        self.set_x(10)
        self.set_font('Arial', 'B', 9)
        self.cell(85, 5, 'LOGISTICA MINASSAL', align='C', ln=0)
        self.cell(20, 5, '', ln=0)
        self.cell(85, 5, 'ASSINATURA CLIENTE', align='C', ln=1)


# --- 3. INTERFACE ---
st.title("📦 Emissão Rápida - Displays")

if not github_ativo():
    alerta_aviso(
        "⚠️ Backup automático no GitHub DESATIVADO (GITHUB_TOKEN / GITHUB_REPO não configurados nos Secrets). "
        "Os dados estão sendo salvos apenas localmente e podem sumir se o app reiniciar."
    )

tela_atual = st.radio(
    "Tela:",
    ["🚀 Emissão Rápida", "📊 Estoque, Amostras, NF e Saídas"],
    horizontal=True,
    key="tela_atual_radio"
)
st.divider()

dados_displays = carregar_e_sincronizar_displays()
lista_displays = [item["nome"] for item in dados_displays]
presets_email = carregar_presets_json()
saidas_atuais = carregar_saidas_json()
entradas_atuais = carregar_entradas_json()
notas_atuais = carregar_notas_json()

grupos_cadastrados = sorted({
    _normalizar_grupo(it.get("grupo", ""), nome_item=it.get("nome", ""), cod_mestre=it.get("codigo_royal", ""))
    for it in dados_displays
} | {"Royal", "Mars", "Geral"})

# --- MONITOR DE AMOSTRAS E DIAS PARA VENCIMENTO ---
amostras_monitoradas = []
for item in dados_displays:
    nome_i = item.get("nome", "")
    venc_i = item.get("data_vencimento", "")
    if _eh_amostra(nome_i, venc_i, bool(item.get("eh_amostra", False))):
        dias_rest, status_txt = _status_vencimento(venc_i)
        saldos_i = item.get("saldos_por_filial", {})
        total_i = sum(int(v) for v in saldos_i.values())
        amostras_monitoradas.append({
            "Display / Amostra": nome_i,
            "Grupo": _normalizar_grupo(item.get("grupo", ""), nome_item=nome_i, cod_mestre=item.get("codigo_royal", "")),
            "Cód. Royal": item.get("codigo_royal", ""),
            "Vencimento": venc_i or "-",
            "Dias / Status": status_txt,
            "_dias": dias_rest if dias_rest is not None else 999999,
            "Saldo Total": total_i
        })

if amostras_monitoradas:
    amostras_monitoradas.sort(key=lambda x: x["_dias"])
    criticas = [a for a in amostras_monitoradas if a["_dias"] <= 15]
    if criticas:
        resumo_crit = " | ".join([f"{a['Display / Amostra']} ({a['Dias / Status']})" for a in criticas[:4]])
        alerta_aviso(f"⏳ Atenção com amostras/vencimentos: {resumo_crit}")

# --- TELA EXCLUSIVA: ESTOQUE, AMOSTRAS, NF E SAÍDAS POR FILIAL ---
if tela_atual == "📊 Estoque, Amostras, NF e Saídas":
    st.subheader("📊 Estoque, Amostras, Notas Fiscais e Saídas por Filial")
    col_vf1, col_vf2, col_vf3 = st.columns([2, 1, 1])
    with col_vf1:
        filial_visao = st.selectbox("Selecione a Filial:", ["Todas"] + TODAS_FILIAIS, key="visao_filial_sel")
    with col_vf2:
        data_ini_visao = st.date_input("Data Inicial:", value=None, format="DD/MM/YYYY", key="visao_data_ini")
    with col_vf3:
        data_fim_visao = st.date_input("Data Final:", value=None, format="DD/MM/YYYY", key="visao_data_fim")

    col_vg1, col_vg2 = st.columns([2, 2])
    with col_vg1:
        grupo_visao = st.selectbox("Filtrar Grupo / Fabricante:", ["Todos"] + grupos_cadastrados, key="visao_grupo_sel")
    with col_vg2:
        st.markdown("<br>", unsafe_allow_html=True)
        ocultar_zerados = st.checkbox("Ocultar itens com Saldo Atual = 0", value=True, key="ocultar_zerados_est")

    st.markdown("### ⏳ Amostras e Controle de Vencimento")
    if not amostras_monitoradas:
        st.info("Nenhuma amostra (iniciando com AM ou com data de vencimento) cadastrada ainda.")
    else:
        amostras_exibir = [
            a for a in amostras_monitoradas
            if (not ocultar_zerados or int(a.get("Saldo Total", 0)) > 0)
            and (grupo_visao == "Todos" or a.get("Grupo") == grupo_visao)
        ]
        if not amostras_exibir:
            st.info("Nenhuma amostra encontrada para o filtro atual.")
        else:
            df_am_visao = pd.DataFrame([{k: v for k, v in a.items() if k != "_dias"} for a in amostras_exibir])
            st.dataframe(df_am_visao, use_container_width=True, hide_index=True)

    st.divider()
    linhas_estoque = []
    filiais_alvo = TODAS_FILIAIS if filial_visao == "Todas" else [filial_visao]
    for item in dados_displays:
        saldos = item.get("saldos_por_filial", {})
        venc_i = item.get("data_vencimento", "")
        grupo_i = _normalizar_grupo(item.get("grupo", ""), nome_item=item.get("nome", ""), cod_mestre=item.get("codigo_royal", ""))
        if grupo_visao != "Todos" and grupo_i != grupo_visao:
            continue
        _, status_v = _status_vencimento(venc_i)
        for fl in filiais_alvo:
            saldo_fl_val = int(saldos.get(fl, 0))
            if ocultar_zerados and saldo_fl_val == 0:
                continue
            linhas_estoque.append({
                "Grupo": grupo_i,
                "Código Royal": item.get("codigo_royal", ""),
                "Display": item.get("nome", ""),
                "Tipo": "Amostra" if _eh_amostra(item.get("nome", ""), venc_i, bool(item.get("eh_amostra", False))) else "Material",
                "Vencimento": venc_i or "-",
                "Prazo": status_v,
                "Filial": fl,
                "Saldo Atual": saldo_fl_val
            })

    df_est_visao = pd.DataFrame(linhas_estoque)
    total_estoque_visao = int(df_est_visao["Saldo Atual"].sum()) if not df_est_visao.empty else 0

    st.markdown("### 📦 Estoque Atual")
    st.caption(f"Filial: **{filial_visao}**  |  Grupo: **{grupo_visao}**  |  Linhas exibidas: **{len(df_est_visao)}**  |  Total em estoque: **{total_estoque_visao}**")
    if df_est_visao.empty:
        st.info("Nenhum item com saldo encontrado para o filtro atual.")
    else:
        st.dataframe(df_est_visao, use_container_width=True, hide_index=True)
        _renderizar_botoes_exportacao(df_est_visao, f"estoque_atual_{_slug_arquivo(filial_visao)}", "exp_est_visao")

    with st.expander("🧹 Limpeza de Itens Zerados em Todas as Filiais"):
        st.caption("Remove do `displays.json` apenas os itens que estiverem com saldo 0 em todas as 4 filiais (histórico de entradas/saídas/notas permanece preservado).")
        conf_limpa_zero = st.checkbox("Confirmo remover itens com saldo 0 em todas as filiais", key="conf_limpa_zero_est")
        if st.button("🧹 Remover Itens Zerados do Cadastro", use_container_width=True, key="btn_limpa_zero_est"):
            if not conf_limpa_zero:
                st.warning("Marque a caixa de confirmação antes de limpar.")
            else:
                ok_lz, rem_lz = limpar_itens_totalmente_zerados()
                if ok_lz and rem_lz:
                    st.session_state["msg_estoque_atualizado"] = f"🧹 Removidos {len(rem_lz)} item(ns) zerado(s): {', '.join(rem_lz[:6])}"
                elif ok_lz:
                    st.session_state["msg_estoque_atualizado"] = "ℹ️ Nenhum item estava zerado em todas as filiais."
                st.rerun()

    st.divider()
    aba_v_notas, aba_v_saidas, aba_v_entradas = st.tabs([
        "🧾 Notas Fiscais Recebidas",
        "📤 Saídas Registradas",
        "📥 Entradas e Ajustes de Estoque"
    ])

    with aba_v_notas:
        if not notas_atuais:
            st.info("Nenhuma nota fiscal lançada ainda.")
        else:
            df_notas_base = pd.DataFrame(notas_atuais)
            if filial_visao != "Todas" and "filial" in df_notas_base.columns:
                df_notas_base = df_notas_base[df_notas_base["filial"] == filial_visao]

            busca_nf = st.text_input("Buscar por Nº da Nota, Grupo, Chave, Material ou Fornecedor:", key="visao_busca_nf").strip().lower()
            datas_nf_parse = pd.to_datetime(df_notas_base.get("data", ""), format="%d/%m/%Y", errors="coerce").dt.date
            mask_nf = pd.Series(True, index=df_notas_base.index)
            if data_ini_visao is not None:
                mask_nf &= datas_nf_parse.isna() | (datas_nf_parse >= data_ini_visao)
            if data_fim_visao is not None:
                mask_nf &= datas_nf_parse.isna() | (datas_nf_parse <= data_fim_visao)

            if not df_notas_base.empty:
                def _bate_nf(row):
                    if grupo_visao != "Todos":
                        grupos_row = [
                            _normalizar_grupo(it_n.get("grupo", ""), nome_item=it_n.get("material_lote", ""), cod_mestre=it_n.get("cod_mestre", ""), forn=it_n.get("forn", ""))
                            for it_n in row.get("itens", [])
                        ]
                        if grupo_visao not in grupos_row and grupo_visao not in str(row.get("grupo", "")):
                            return False
                    if not busca_nf:
                        return True
                    if (
                        busca_nf in str(row.get("nota", "")).lower()
                        or busca_nf in str(row.get("grupo", "")).lower()
                        or busca_nf in str(row.get("chave_nfe", "")).lower()
                        or busca_nf in str(row.get("observacao", "")).lower()
                    ):
                        return True
                    for it_n in row.get("itens", []):
                        if (
                            busca_nf in str(it_n.get("material_lote", "")).lower()
                            or busca_nf in str(it_n.get("cod_mestre", "")).lower()
                            or busca_nf in str(it_n.get("grupo", "")).lower()
                            or busca_nf in str(it_n.get("forn", "")).lower()
                        ):
                            return True
                    return False
                mask_nf &= df_notas_base.apply(_bate_nf, axis=1)

            df_notas_filt = df_notas_base[mask_nf]
            total_un_nf = int(df_notas_filt["total_qtd"].sum()) if not df_notas_filt.empty and "total_qtd" in df_notas_filt.columns else 0
            st.caption(f"Filial: **{filial_visao}**  |  Notas encontradas: **{len(df_notas_filt)}**  |  Total de unidades recebidas: **{total_un_nf}**")

            if df_notas_filt.empty:
                st.info("Nenhuma nota fiscal encontrada para os filtros selecionados.")
            else:
                cols_resumo_nf = [c for c in ["data", "nota", "filial", "grupo", "qtd_itens", "total_qtd", "chave_nfe", "observacao", "data_hora_registro"] if c in df_notas_filt.columns]
                df_resumo_nf_exibir = df_notas_filt[cols_resumo_nf].iloc[::-1]
                st.dataframe(df_resumo_nf_exibir, use_container_width=True, hide_index=True)

                linhas_itens_nf = []
                for _, r_nf in df_notas_filt.iloc[::-1].iterrows():
                    for it_n in r_nf.get("itens", []):
                        venc_it = it_n.get("data_vencimento", "")
                        _, prazo_it = _status_vencimento(venc_it)
                        grupo_it = _normalizar_grupo(it_n.get("grupo", ""), nome_item=it_n.get("material_lote", ""), cod_mestre=it_n.get("cod_mestre", ""), forn=it_n.get("forn", ""))
                        if grupo_visao != "Todos" and grupo_it != grupo_visao:
                            continue
                        linhas_itens_nf.append({
                            "Data": r_nf.get("data", ""),
                            "Nota": r_nf.get("nota", ""),
                            "Filial": r_nf.get("filial", ""),
                            "Grupo": grupo_it,
                            "Material/Lote": it_n.get("material_lote", ""),
                            "Cód. Mestre": it_n.get("cod_mestre", ""),
                            "Forn": it_n.get("forn", ""),
                            "Qtd": it_n.get("qtd", 0),
                            "Vencimento": venc_it or "-",
                            "Prazo": prazo_it
                        })
                if linhas_itens_nf:
                    st.markdown("#### Detalhamento dos Itens das Notas")
                    df_itens_nf = pd.DataFrame(linhas_itens_nf)
                    st.dataframe(df_itens_nf, use_container_width=True, hide_index=True)
                    _renderizar_botoes_exportacao(df_itens_nf, f"notas_fiscais_itens_{_slug_arquivo(filial_visao)}", "exp_nf_itens")

            st.divider()
            st.markdown("#### 🗑️ Apagar Nota Fiscal e Estornar Estoque")
            opcoes_nf_indices = list(range(len(notas_atuais)))
            idx_nf_apagar = st.selectbox(
                "Selecione a nota para apagar:",
                options=opcoes_nf_indices[::-1],
                format_func=lambda i: (
                    f"NF {notas_atuais[i].get('nota', '-')} | "
                    f"Data: {notas_atuais[i].get('data', '-')} | "
                    f"Filial: {notas_atuais[i].get('filial', '-')} | "
                    f"Qtd: {notas_atuais[i].get('total_qtd', 0)}"
                ),
                key="sel_nf_apagar_visao"
            )
            obs_apagar_nf = st.text_input(
                "Motivo para apagar a nota (Opcional):",
                placeholder="Ex: Nota não chegou na filial / lançamento duplicado",
                key="obs_apagar_nf_visao"
            )
            conf_apagar_nf = st.checkbox(
                "Confirmo que desejo apagar esta nota e estornar as quantidades dos JSONs no GitHub",
                key="conf_apagar_nf_visao"
            )
            if st.button("🗑️ Apagar Nota e Estornar JSONs", use_container_width=True, key="btn_apagar_nf_visao"):
                if not conf_apagar_nf:
                    st.warning("Marque a caixa de confirmação antes de apagar a nota.")
                else:
                    ok_ap, msg_ap = estornar_e_excluir_nota_fiscal(int(idx_nf_apagar), observacao_estorno=obs_apagar_nf)
                    if ok_ap:
                        st.session_state["msg_estoque_atualizado"] = f"✅ {msg_ap}"
                    else:
                        st.session_state["msg_estoque_atualizado"] = f"⚠️ {msg_ap}"
                    st.rerun()

    with aba_v_saidas:
        if not saidas_atuais:
            st.info("Nenhuma saída registrada.")
        else:
            df_saidas_visao = pd.DataFrame(saidas_atuais)
            if filial_visao != "Todas" and "filial" in df_saidas_visao.columns:
                df_saidas_visao = df_saidas_visao[df_saidas_visao["filial"] == filial_visao]

            opcoes_disp_v = sorted(df_saidas_visao["display"].dropna().unique().tolist()) if "display" in df_saidas_visao.columns else []
            col_vs1, col_vs2 = st.columns(2)
            with col_vs1:
                disp_visao_s = st.selectbox("Filtrar Display (Saídas):", ["Todos"] + opcoes_disp_v, key="visao_disp_saida")
            with col_vs2:
                busca_visao_s = st.text_input("Buscar Cliente / Grupo / Cód. Royal / Recibo:", key="visao_busca_saida").strip().lower()

            if disp_visao_s != "Todos" and "display" in df_saidas_visao.columns:
                df_saidas_visao = df_saidas_visao[df_saidas_visao["display"] == disp_visao_s]

            df_saidas_visao = _filtrar_dataframe_por_periodo(df_saidas_visao, data_ini_visao, data_fim_visao, "data_hora")

            if not df_saidas_visao.empty:
                if grupo_visao != "Todos" and "grupo" in df_saidas_visao.columns:
                    df_saidas_visao = df_saidas_visao[df_saidas_visao["grupo"] == grupo_visao]
                if busca_visao_s:
                    mask_vs = (
                        df_saidas_visao.get("codigo_royal", pd.Series("", index=df_saidas_visao.index)).astype(str).str.lower().str.contains(busca_visao_s, na=False)
                        | df_saidas_visao.get("grupo", pd.Series("", index=df_saidas_visao.index)).astype(str).str.lower().str.contains(busca_visao_s, na=False)
                        | df_saidas_visao.get("nome_cliente", pd.Series("", index=df_saidas_visao.index)).astype(str).str.lower().str.contains(busca_visao_s, na=False)
                        | df_saidas_visao.get("codigo_cliente", pd.Series("", index=df_saidas_visao.index)).astype(str).str.lower().str.contains(busca_visao_s, na=False)
                        | df_saidas_visao.get("id_recibo", pd.Series("", index=df_saidas_visao.index)).astype(str).str.lower().str.contains(busca_visao_s, na=False)
                    )
                    df_saidas_visao = df_saidas_visao[mask_vs]

            total_saidas_qtd = int(df_saidas_visao["quantidade"].sum()) if not df_saidas_visao.empty and "quantidade" in df_saidas_visao.columns else 0
            st.caption(f"Filial: **{filial_visao}**  |  Registros de saída: **{len(df_saidas_visao)}**  |  Total que saiu: **{total_saidas_qtd}**")

            if df_saidas_visao.empty:
                st.info("Nenhuma saída encontrada para os filtros selecionados.")
            else:
                colunas_saidas = [c for c in ["data_hora", "id_recibo", "grupo", "codigo_royal", "display", "quantidade", "filial", "codigo_cliente", "nome_cliente", "observacao"] if c in df_saidas_visao.columns]
                df_saidas_exibir = df_saidas_visao[colunas_saidas].iloc[::-1]
                st.dataframe(df_saidas_exibir, use_container_width=True, hide_index=True)
                _renderizar_botoes_exportacao(df_saidas_exibir, f"saidas_displays_{_slug_arquivo(filial_visao)}", "exp_saidas_visao")

    with aba_v_entradas:
        if not entradas_atuais:
            st.info("Nenhuma entrada ou ajuste de estoque registrado ainda.")
        else:
            df_entradas_visao = pd.DataFrame(entradas_atuais)
            if filial_visao != "Todas" and "filial" in df_entradas_visao.columns:
                df_entradas_visao = df_entradas_visao[df_entradas_visao["filial"] == filial_visao]

            opcoes_disp_e = sorted(df_entradas_visao["display"].dropna().unique().tolist()) if "display" in df_entradas_visao.columns else []
            col_ve1, col_ve2 = st.columns(2)
            with col_ve1:
                disp_visao_e = st.selectbox("Filtrar Display (Entradas):", ["Todos"] + opcoes_disp_e, key="visao_disp_entrada")
            with col_ve2:
                busca_visao_e = st.text_input("Buscar Grupo / Cód. Royal / Operação / Obs:", key="visao_busca_entrada").strip().lower()

            if disp_visao_e != "Todos" and "display" in df_entradas_visao.columns:
                df_entradas_visao = df_entradas_visao[df_entradas_visao["display"] == disp_visao_e]

            df_entradas_visao = _filtrar_dataframe_por_periodo(df_entradas_visao, data_ini_visao, data_fim_visao, "data_hora")

            if not df_entradas_visao.empty:
                if grupo_visao != "Todos" and "grupo" in df_entradas_visao.columns:
                    df_entradas_visao = df_entradas_visao[df_entradas_visao["grupo"] == grupo_visao]
                if busca_visao_e:
                    mask_ve = (
                        df_entradas_visao.get("codigo_royal", pd.Series("", index=df_entradas_visao.index)).astype(str).str.lower().str.contains(busca_visao_e, na=False)
                        | df_entradas_visao.get("grupo", pd.Series("", index=df_entradas_visao.index)).astype(str).str.lower().str.contains(busca_visao_e, na=False)
                        | df_entradas_visao.get("tipo_operacao", pd.Series("", index=df_entradas_visao.index)).astype(str).str.lower().str.contains(busca_visao_e, na=False)
                        | df_entradas_visao.get("observacao", pd.Series("", index=df_entradas_visao.index)).astype(str).str.lower().str.contains(busca_visao_e, na=False)
                    )
                    df_entradas_visao = df_entradas_visao[mask_ve]

            saldo_liquido_mov = int(df_entradas_visao["diferenca"].sum()) if not df_entradas_visao.empty and "diferenca" in df_entradas_visao.columns else 0
            st.caption(f"Filial: **{filial_visao}**  |  Movimentações: **{len(df_entradas_visao)}**  |  Variação líquida no período: **{saldo_liquido_mov:+d}**")

            if df_entradas_visao.empty:
                st.info("Nenhuma entrada ou ajuste encontrado para os filtros selecionados.")
            else:
                colunas_entradas = [c for c in ["data_hora", "tipo_operacao", "grupo", "codigo_royal", "display", "filial", "saldo_anterior", "diferenca", "saldo_novo", "observacao"] if c in df_entradas_visao.columns]
                df_entradas_exibir = df_entradas_visao[colunas_entradas].iloc[::-1]
                st.dataframe(df_entradas_exibir, use_container_width=True, hide_index=True)
                _renderizar_botoes_exportacao(df_entradas_exibir, f"entradas_estoque_{_slug_arquivo(filial_visao)}", "exp_entradas_visao")

    if "msg_estoque_atualizado" in st.session_state:
        alerta_sucesso(st.session_state.pop("msg_estoque_atualizado"))

    st.stop()

# --- TELA PRINCIPAL: EMISSÃO RÁPIDA ---
if not os.path.exists("logo.png") and not os.path.exists("logo.jpg"):
    alerta_aviso("⚠️ O logotipo não foi encontrado no sistema. Suba um arquivo com o nome 'logo.png' ou 'logo.jpg' no GitHub para que ele apareça no PDF.")

try:
    df_clientes = carregar_planilha()
except FileNotFoundError:
    alerta_erro("❌ O arquivo de clientes não foi encontrado.")
    st.stop()

# --- DIAGNÓSTICO E TESTE RÁPIDO DE PERSISTÊNCIA ---
with st.expander("🧪 Status da Persistência (GitHub) e Leitura dos JSONs"):
    token_gh, repo_gh, branch_gh = _github_config()
    col_st1, col_st2 = st.columns([3, 1])
    with col_st1:
        st.write("**Sincronização GitHub ativa?**", "✅ Sim" if github_ativo() else "❌ Não")
        if github_ativo():
            st.write("**Repositório:**", repo_gh, "| **Branch de dados:**", branch_gh)
    with col_st2:
        if st.button("🔄 Sincronizar Agora", use_container_width=True, key="btn_forcar_sync_gh"):
            _limpar_caches_github()
            st.rerun()

    aba_t_notas, aba_t_saidas, aba_t_entradas, aba_t_disp, aba_t_preset = st.tabs([
        "🧾 Notas Fiscais (JSON)",
        "📤 Saídas (JSON)",
        "📥 Entradas/Ajustes (JSON)",
        "📦 Displays (JSON)",
        "✉️ Presets (JSON)"
    ])

    with aba_t_notas:
        st.write("Total de notas em notas_fiscais.json:", len(notas_atuais))
        st.json(notas_atuais)

    with aba_t_saidas:
        st.write("Total de registros em saidas_displays.json:", len(saidas_atuais))
        st.json(saidas_atuais)

    with aba_t_entradas:
        st.write("Total de registros em entradas_displays.json:", len(entradas_atuais))
        st.json(entradas_atuais)

    with aba_t_disp:
        st.json(dados_displays)

    with aba_t_preset:
        st.json(presets_email)

if "msg_estoque_atualizado" in st.session_state:
    alerta_sucesso(st.session_state.pop("msg_estoque_atualizado"))

# --- ENTRADA DE NOTA FISCAL (NF) COM IMPORTAÇÃO XML, CHAVE, GRUPO E EXCLUSÃO ---
if "itens_nf_rascunho" not in st.session_state:
    st.session_state["itens_nf_rascunho"] = []

with st.expander("🧾 Entrada de Nota Fiscal (NF) — Importar XML / Chave / Apagar", expanded="manter_expander_nf" in st.session_state):
    aba_nf_lancar, aba_nf_apagar = st.tabs(["➕ Lançar / Importar NF", "🗑️ Apagar Nota Lançada"])

    with aba_nf_lancar:
        st.markdown("#### 📄 Importar XML da NF-e (Preenche Nota, Data, Fornecedor e Todos os Itens)")
        xml_nf_upload = st.file_uploader("Selecione o arquivo XML da nota fiscal:", type=["xml"], key="nf_xml_upload")
        if xml_nf_upload is not None:
            assinatura_xml = f"{xml_nf_upload.name}_{xml_nf_upload.size}"
            if st.session_state.get("ultimo_xml_processado") != assinatura_xml:
                dados_xml, msg_xml = _interpretar_xml_nfe(xml_nf_upload.getvalue())
                st.session_state["ultimo_xml_processado"] = assinatura_xml
                if not dados_xml:
                    st.warning(msg_xml)
                else:
                    if dados_xml["numero_nota"]:
                        st.session_state["nf_numero_input"] = dados_xml["numero_nota"]
                    if dados_xml["data_emissao"]:
                        st.session_state["nf_data_input"] = dados_xml["data_emissao"]
                    if dados_xml["fornecedor"]:
                        st.session_state["nf_forn_input"] = dados_xml["fornecedor"]
                    if dados_xml["chave_nfe"]:
                        st.session_state["nf_chave_input"] = dados_xml["chave_nfe"]
                    if dados_xml["itens"]:
                        st.session_state["itens_nf_rascunho"] = dados_xml["itens"]
                    st.session_state["msg_estoque_atualizado"] = (
                        f"📄 XML importado! NF {dados_xml['numero_nota'] or '-'} com "
                        f"{len(dados_xml['itens'])} item(ns) carregado(s) na grade."
                    )
                    st.session_state["manter_expander_nf"] = True
                    st.rerun()

        st.markdown("#### 🔑 Preenchimento por Chave da NF-e (44 dígitos)")
        col_ch1, col_ch2 = st.columns([3, 1])
        with col_ch1:
            chave_nfe_input = st.text_input(
                "Cole a Chave de Acesso (44 dígitos):",
                placeholder="Ex: 35261212345678000199550010009003791123456789",
                key="nf_chave_input"
            )
        with col_ch2:
            st.markdown("<br>", unsafe_allow_html=True)
            buscar_chave_clicado = st.button("🔍 Ler Chave", use_container_width=True, key="btn_buscar_chave_nf")

        if buscar_chave_clicado:
            info_chave, msg_chave = _interpretar_chave_nfe(chave_nfe_input)
            if not info_chave:
                st.warning(msg_chave)
            else:
                st.session_state["nf_numero_input"] = info_chave["numero_nota"]
                if info_chave["data_sugerida"]:
                    st.session_state["nf_data_input"] = info_chave["data_sugerida"]
                if not str(st.session_state.get("nf_forn_input", "") or "").strip():
                    st.session_state["nf_forn_input"] = info_chave["fornecedor_sugerido"]
                st.session_state["msg_estoque_atualizado"] = (
                    f"🔑 Chave lida! NF: {info_chave['numero_nota']} | "
                    f"Série: {info_chave['serie']} | Competência: {info_chave['competencia']} | "
                    f"Emitente: {info_chave['cnpj_emitente']}. Se tiver o XML, importe acima; senão adicione os itens abaixo."
                )
                st.session_state["manter_expander_nf"] = True
                st.rerun()

        st.divider()
        st.markdown("#### Dados da Nota")
        col_nf1, col_nf2, col_nf3 = st.columns([1.5, 1.5, 1.2])
        with col_nf1:
            numero_nota_input = st.text_input("Nota:", placeholder="Ex: 900379 ou fict", key="nf_numero_input")
        with col_nf2:
            filial_nf_input = st.selectbox("Filial:", TODAS_FILIAIS, key="nf_filial_input")
        with col_nf3:
            data_nf_input = st.date_input("Data da Nota:", value=agora_br().date(), format="DD/MM/YYYY", key="nf_data_input")

        st.markdown("#### Edição de Itens")
        col_it1, col_it2 = st.columns([2, 1.5])
        with col_it1:
            mat_lote_input = st.text_input("Material/Lote:", placeholder="Ex: AM DISPLAY ou DISPLAY...", key="nf_mat_lote_input")
        with col_it2:
            cod_mestre_input = st.text_input("Cód. Mestre / Royal:", placeholder="Ex: ROYMMK2952", key="nf_cod_mestre_input")

        col_grp1, col_grp2 = st.columns([1.5, 1.5])
        with col_grp1:
            grupo_nf_sel = st.selectbox("Grupo / Fabricante:", ["Royal", "Mars", "Outro"], key="nf_grupo_sel")
        with col_grp2:
            if grupo_nf_sel == "Outro":
                grupo_nf_custom = st.text_input("Digite o Grupo / Fabricante:", placeholder="Ex: NESTLÉ / PREMIER / OUTRO", key="nf_grupo_custom")
            else:
                grupo_nf_custom = ""

        grupo_nf_definido = _normalizar_grupo(
            grupo_nf_custom if grupo_nf_sel == "Outro" else grupo_nf_sel,
            nome_item=mat_lote_input,
            cod_mestre=cod_mestre_input,
            forn=st.session_state.get("nf_forn_input", "")
        )

        col_it3, col_it4, col_it5 = st.columns([1.8, 0.9, 1.3])
        with col_it3:
            forn_input = st.text_input("Forn:", placeholder="Ex: ROYAL CANIN", key="nf_forn_input")
        with col_it4:
            qtd_nf_input = st.number_input("Qtd:", min_value=1, step=1, value=1, key="nf_qtd_input")
        with col_it5:
            usar_venc_nf = st.checkbox("Informar Vencimento?", key="nf_usar_venc")
            if usar_venc_nf:
                venc_nf_input = st.date_input("Vencimento:", value=agora_br().date(), format="DD/MM/YYYY", key="nf_venc_input")
            else:
                venc_nf_input = None

        if _eh_amostra(mat_lote_input, venc_nf_input):
            _, st_v_nf = _status_vencimento(venc_nf_input)
            st.caption(f"🧪 Identificado como **AMOSTRA** ({st_v_nf}) | Grupo: **{grupo_nf_definido}**.")
        else:
            st.caption(f"🏷️ Grupo que será gravado no item: **{grupo_nf_definido}**.")

        col_btn_nf1, col_btn_nf2 = st.columns([1.5, 1])
        with col_btn_nf1:
            if st.button("➕ ADD Item na Nota", use_container_width=True, key="btn_add_item_nf"):
                if not mat_lote_input.strip():
                    st.warning("Informe o Material/Lote antes de adicionar.")
                else:
                    st.session_state["itens_nf_rascunho"].append({
                        "material_lote": mat_lote_input.strip().upper(),
                        "cod_mestre": cod_mestre_input.strip().upper(),
                        "forn": forn_input.strip().upper(),
                        "grupo": grupo_nf_definido,
                        "qtd": int(qtd_nf_input),
                        "data_vencimento": _formatar_data_br(venc_nf_input)
                    })
                    st.session_state["manter_expander_nf"] = True
                    st.rerun()
        with col_btn_nf2:
            if st.button("🧹 Limpar Itens", use_container_width=True, key="btn_limpar_itens_nf"):
                st.session_state["itens_nf_rascunho"] = []
                st.session_state["manter_expander_nf"] = True
                st.rerun()

        rascunho = st.session_state["itens_nf_rascunho"]
        if rascunho:
            df_rascunho = pd.DataFrame([
                {
                    "GRUPO": r.get("grupo") or "Geral",
                    "MATERIAL/LOTE": r["material_lote"],
                    "CÓD MESTRE": r["cod_mestre"],
                    "FORN": r["forn"],
                    "QTD": r["qtd"],
                    "VENCIMENTO": r.get("data_vencimento") or "-"
                }
                for r in rascunho
            ])
            st.dataframe(df_rascunho, use_container_width=True, hide_index=True)

            idx_remover = st.selectbox(
                "Remover item da grade (opcional):",
                options=list(range(len(rascunho))),
                format_func=lambda i: f"#{i+1} — [{rascunho[i].get('grupo') or 'Geral'}] {rascunho[i]['material_lote']} (Qtd: {rascunho[i]['qtd']})",
                key="nf_idx_remover"
            )
            if st.button("❌ REMOVER Item Selecionado", use_container_width=True, key="btn_remover_item_nf"):
                st.session_state["itens_nf_rascunho"].pop(int(idx_remover))
                st.session_state["manter_expander_nf"] = True
                st.rerun()
        else:
            st.caption("Nenhum item adicionado à nota ainda.")

        obs_nf_input = st.text_input("Observação da Nota (Opcional):", placeholder="Ex: Conferido na descarga", key="nf_obs_input")

        if st.button("💾 FINALIZAR NOTA (Reflete no Estoque e JSONs)", use_container_width=True, key="btn_finalizar_nf"):
            if not numero_nota_input.strip():
                st.warning("Informe o número ou identificação da Nota.")
            elif not rascunho:
                st.warning("Adicione pelo menos um item antes de finalizar a nota.")
            else:
                ok_nf, msg_nf = finalizar_nota_fiscal_entrada(
                    numero_nota=numero_nota_input,
                    filial=filial_nf_input,
                    data_nf_str=data_nf_input.strftime("%d/%m/%Y"),
                    itens_nota=rascunho,
                    observacao=obs_nf_input,
                    chave_nfe=chave_nfe_input
                )
                st.session_state["itens_nf_rascunho"] = []
                st.session_state["msg_estoque_atualizado"] = ("✅ " if ok_nf else "⚠️ ") + msg_nf
                st.session_state["manter_expander_nf"] = True
                st.rerun()

    with aba_nf_apagar:
        if not notas_atuais:
            st.info("Nenhuma nota fiscal lançada para apagar.")
        else:
            opcoes_nf_exp = list(range(len(notas_atuais)))
            idx_nf_exp = st.selectbox(
                "Selecione a nota fiscal para apagar e estornar:",
                options=opcoes_nf_exp[::-1],
                format_func=lambda i: (
                    f"NF {notas_atuais[i].get('nota', '-')} | "
                    f"Data: {notas_atuais[i].get('data', '-')} | "
                    f"Filial: {notas_atuais[i].get('filial', '-')} | "
                    f"Qtd: {notas_atuais[i].get('total_qtd', 0)}"
                ),
                key="sel_nf_apagar_exp"
            )
            nota_sel_preview = notas_atuais[int(idx_nf_exp)]
            itens_prev_str = ", ".join([f"{it.get('qtd', 0)}x {it.get('material_lote', '')}" for it in nota_sel_preview.get("itens", [])])
            st.caption(f"Itens que serão estornados de **{nota_sel_preview.get('filial', '-')}**: {itens_prev_str or '-'}")

            obs_nf_exp_apagar = st.text_input(
                "Motivo para apagar a nota (Opcional):",
                placeholder="Ex: Nota ainda não chegou na filial / lançamento duplicado",
                key="obs_apagar_nf_exp"
            )
            conf_nf_exp_apagar = st.checkbox(
                "Confirmo que desejo apagar esta nota e estornar os saldos nos JSONs no GitHub",
                key="conf_apagar_nf_exp"
            )
            if st.button("🗑️ Apagar Nota e Estornar Tudo dos JSONs", use_container_width=True, key="btn_apagar_nf_exp"):
                if not conf_nf_exp_apagar:
                    st.warning("Marque a caixa de confirmação antes de apagar a nota.")
                else:
                    ok_ap_e, msg_ap_e = estornar_e_excluir_nota_fiscal(int(idx_nf_exp), observacao_estorno=obs_nf_exp_apagar)
                    st.session_state["msg_estoque_atualizado"] = ("✅ " if ok_ap_e else "⚠️ ") + msg_ap_e
                    st.session_state["manter_expander_nf"] = True
                    st.rerun()

# --- CADASTRAR DISPLAY, ATUALIZAR ESTOQUE / FOTO, EXCLUIR E PRESETS DE E-MAIL ---
with st.expander("📋 Cadastrar Display, Amostra, Estoque, Foto, Exclusão e Presets", expanded="manter_expander_estoque" in st.session_state):
    aba_cad, aba_inc_lote, aba_est, aba_del_disp, aba_preset = st.tabs([
        "➕ Novo / Salvar Display",
        "📥 Incluir Saldo por Filial",
        "🔄 Estoque e Foto",
        "🗑️ Excluir Display",
        "✉️ Presets de E-mail"
    ])

    with aba_cad:
        c1, c2 = st.columns([1, 2])
        with c1:
            royal_cad = st.text_input("Código Royal:", placeholder="Ex: ROYMMK1234", key="royal_cad_json")
        with c2:
            novo_display_input = st.text_input("Nome do material/display/amostra:", placeholder="Ex: AM DISPLAY... ou DISPLAY...", key="novo_display_json")

        cg1, cg2 = st.columns([1.5, 1.5])
        with cg1:
            grupo_cad_sel = st.selectbox("Grupo / Fabricante:", ["Royal", "Mars", "Outro"], key="grupo_cad_sel")
        with cg2:
            if grupo_cad_sel == "Outro":
                grupo_cad_custom = st.text_input("Digite o Grupo / Fabricante:", placeholder="Ex: PREMIER / NESTLÉ", key="grupo_cad_custom")
            else:
                grupo_cad_custom = ""

        grupo_cad_final = _normalizar_grupo(
            grupo_cad_custom if grupo_cad_sel == "Outro" else grupo_cad_sel,
            nome_item=novo_display_input,
            cod_mestre=royal_cad
        )

        c3, c4, c5 = st.columns([1.8, 1, 1.2])
        with c3:
            filial_cadastro = st.selectbox("Filial:", TODAS_FILIAIS, key="filial_display_json")
        with c4:
            saldo_cadastro = st.number_input("Saldo:", min_value=0, step=1, value=0, key="saldo_display_json")
        with c5:
            tem_venc_cad = st.checkbox("Tem vencimento?", key="tem_venc_cad_json")
            venc_cad = st.date_input("Data Vencimento:", value=agora_br().date(), format="DD/MM/YYYY", key="venc_cad_json") if tem_venc_cad else None

        if _eh_amostra(novo_display_input, venc_cad):
            _, st_v_cad = _status_vencimento(venc_cad)
            st.caption(f"🧪 Classificado como **AMOSTRA** ({st_v_cad}) | Grupo: **{grupo_cad_final}**.")
        else:
            st.caption(f"🏷️ Grupo: **{grupo_cad_final}**.")

        obs_cad = st.text_input("Observação da entrada/cadastro (Opcional):", placeholder="Ex: Recebimento inicial / NF 1234", key="obs_cad_json")
        st.caption("A imagem será salva no GitHub e vinculada pelo Código Royal (ex.: `ROYMMK1234.png`) ou pelo nome do display.")
        foto_cad = st.file_uploader("Upload de foto:", type=["png", "jpg", "jpeg"], key="foto_cad_json")

        if st.button("💾 Salvar no displays.json", use_container_width=True):
            if novo_display_input.strip():
                royal_limpo = royal_cad.strip().upper()
                caminho_foto = salvar_imagem_upload(foto_cad, royal_limpo, nome_display=novo_display_input)
                status, ok_gh = upsert_display_json(
                    royal_limpo,
                    novo_display_input,
                    filial_cadastro,
                    saldo_cadastro,
                    caminho_imagem=caminho_foto,
                    observacao=obs_cad,
                    data_vencimento=venc_cad,
                    grupo=grupo_cad_final
                )
                sufixo_gh = " e sincronizado no GitHub!" if ok_gh and github_ativo() else "!"
                if status == "criado":
                    st.session_state["msg_estoque_atualizado"] = f"✅ Display cadastrado em {filial_cadastro} com saldo {int(saldo_cadastro)}{sufixo_gh}"
                else:
                    st.session_state["msg_estoque_atualizado"] = f"✅ Display atualizado em {filial_cadastro} com saldo {int(saldo_cadastro)}{sufixo_gh}"
                st.session_state["manter_expander_estoque"] = True
                st.rerun()
            else:
                st.warning("Digite o nome do material/display.")

    with aba_inc_lote:
        if not lista_displays:
            st.info("Nenhum display cadastrado ainda.")
        else:
            disp_lote = st.selectbox("Escolha o display para incluir saldo:", lista_displays, key="disp_lote_sel")
            modo_lote = st.radio(
                "Operação para os valores preenchidos:",
                ["Somar saldo (+)", "Definir saldo exato (=)"],
                horizontal=True,
                key="modo_lote_radio"
            )
            st.caption("Deixe em branco e pressione Tab/Enter em uma filial para desconsiderá-la.")

            item_lote = obter_item_display(dados_displays, disp_lote) or {}
            saldos_atuais_lote = item_lote.get("saldos_por_filial", {})
            venc_lote = item_lote.get("data_vencimento", "")
            grupo_lote = _normalizar_grupo(item_lote.get("grupo", ""), nome_item=disp_lote, cod_mestre=item_lote.get("codigo_royal", ""))
            st.caption(f"🏷️ Grupo atual: **{grupo_lote}**")
            if _eh_amostra(disp_lote, venc_lote, bool(item_lote.get("eh_amostra", False))):
                _, st_v_lote = _status_vencimento(venc_lote)
                st.caption(f"🧪 Amostra — Vencimento: `{venc_lote or '-'}` ({st_v_lote})")

            entradas_filiais = {}
            for fl in TODAS_FILIAIS:
                atual_fl = int(saldos_atuais_lote.get(fl, 0))
                txt_val = st.text_input(
                    f"{fl} (Saldo atual: {atual_fl})",
                    placeholder="Em branco = desconsiderar",
                    key=f"inc_saldo_{_slug_arquivo(disp_lote)}_{_slug_arquivo(fl)}"
                )
                entradas_filiais[fl] = _parse_valor_opcional_enter(txt_val)

            obs_lote = st.text_input("Observação da movimentação em lote (Opcional):", placeholder="Ex: Reposição semanal / Inventário", key="obs_lote_json")

            if st.button("📥 Incluir Saldo", use_container_width=True, key="btn_incluir_saldo_lote"):
                modo_op = "somar" if modo_lote.startswith("Somar") else "definir"
                ok, resumo_alt = atualizar_saldos_multiplas_filiais(disp_lote, entradas_filiais, modo=modo_op, observacao=obs_lote)
                if ok and resumo_alt:
                    st.session_state["msg_estoque_atualizado"] = f"✅ Saldos atualizados para '{disp_lote}': " + " | ".join(resumo_alt)
                elif ok:
                    st.session_state["msg_estoque_atualizado"] = f"ℹ️ Nenhuma filial alterada para '{disp_lote}' (todas deixadas em branco/zero)."
                st.session_state["manter_expander_estoque"] = True
                st.rerun()

    with aba_est:
        if not lista_displays:
            st.info("Nenhum display cadastrado ainda.")
        else:
            disp_existente = st.selectbox("Escolha o display já cadastrado:", lista_displays, key="disp_est_sel")
            item_atual = obter_item_display(dados_displays, disp_existente)
            royal_atual = item_atual.get("codigo_royal", "") if item_atual else ""
            venc_atual = item_atual.get("data_vencimento", "") if item_atual else ""
            grupo_atual = _normalizar_grupo(item_atual.get("grupo", "") if item_atual else "", nome_item=disp_existente, cod_mestre=royal_atual)

            filial_est = st.selectbox("Filial para atualizar:", TODAS_FILIAIS, key="filial_est_sel")
            saldo_atual_est = obter_saldo_display(dados_displays, disp_existente, filial_est)

            royal_key = f"royal_est_edit_{_slug_arquivo(disp_existente)}"
            if royal_key not in st.session_state:
                st.session_state[royal_key] = royal_atual

            royal_edit = st.text_input("Código Royal:", key=royal_key)
            royal_para_busca = royal_edit.strip().upper() or royal_atual
            img_atual = _resolver_imagem_por_codigo_royal(royal_para_busca, nome_display=disp_existente)

            col_ge1, col_ge2 = st.columns([1.5, 1.5])
            with col_ge1:
                grupo_est_sel = st.selectbox(
                    "Grupo / Fabricante:",
                    ["Manter atual", "Royal", "Mars", "Outro"],
                    key=f"grupo_est_sel_{_slug_arquivo(disp_existente)}"
                )
            with col_ge2:
                if grupo_est_sel == "Outro":
                    grupo_est_custom = st.text_input("Novo Grupo / Fabricante:", placeholder="Ex: PREMIER", key=f"grupo_est_custom_{_slug_arquivo(disp_existente)}")
                else:
                    grupo_est_custom = ""

            if grupo_est_sel == "Manter atual":
                grupo_est_final = ""
            elif grupo_est_sel == "Outro":
                grupo_est_final = grupo_est_custom.strip()
            else:
                grupo_est_final = grupo_est_sel

            dt_v_atual = _parse_data_flexivel(venc_atual)
            _, st_v_est = _status_vencimento(dt_v_atual)

            col_res, col_img = st.columns([2, 1])
            with col_res:
                st.markdown(
                    f'<div style="background-color: #EEF4FA; border: 1px solid #BFD4EA; border-radius: 6px; padding: 10px 12px; color: #0D3B66; margin-bottom: 10px;">'
                    f'<b>Grupo atual:</b> {grupo_atual}<br>'
                    f'<b>Código Royal atual:</b> {royal_atual or "Não informado"}<br>'
                    f'<b>Saldo atual em {filial_est}:</b> {saldo_atual_est}<br>'
                    f'<b>Vencimento atual:</b> {venc_atual or "-"} ({st_v_est})'
                    f'</div>',
                    unsafe_allow_html=True
                )
            with col_img:
                if img_atual and os.path.exists(img_atual):
                    st.image(img_atual, caption=f"Imagem: {os.path.basename(img_atual)}", width=130)
                else:
                    st.caption(f"Sem foto encontrada para `{royal_para_busca or disp_existente}`.")

            atualizar_venc_est = st.checkbox("Definir / atualizar data de vencimento?", value=bool(dt_v_atual), key=f"chk_venc_est_{_slug_arquivo(disp_existente)}")
            novo_venc_est = st.date_input("Data de Vencimento:", value=dt_v_atual or agora_br().date(), format="DD/MM/YYYY", key=f"dt_venc_est_{_slug_arquivo(disp_existente)}") if atualizar_venc_est else None

            foto_edit = st.file_uploader("Upload de foto:", type=["png", "jpg", "jpeg"], key=f"foto_est_edit_{_slug_arquivo(disp_existente)}")
            tipo_ajuste = st.radio("Como deseja atualizar o saldo?", ["Somar entrada (+)", "Definir saldo exato (=)"], horizontal=True, key="tipo_ajuste_est")

            if tipo_ajuste == "Somar entrada (+)":
                qtd_entrada = st.number_input("Quantidade de entrada:", min_value=0, step=1, value=0, key="qtd_entrada_est")
                novo_saldo_previsto = saldo_atual_est + int(qtd_entrada)
                label_op_est = "Entrada de Estoque (+)"
            else:
                novo_saldo_previsto = st.number_input("Novo saldo exato:", min_value=0, step=1, value=saldo_atual_est, key="novo_saldo_exato_est")
                label_op_est = "Ajuste de Saldo Exato (=)"

            obs_est = st.text_input("Observação da entrada/ajuste (Opcional):", placeholder="Ex: Recebimento Royal / Contagem física", key="obs_est_json")
            st.caption(f"Prévia após salvar: **{saldo_atual_est}** → **{int(novo_saldo_previsto)}** em **{filial_est}**")

            confirmar_ajuste = st.checkbox("Confirmo a atualização no displays.json", key="conf_ajuste_est")
            if st.button("🔄 Atualizar Estoque / Foto", use_container_width=True):
                if not confirmar_ajuste:
                    st.warning("Marque a caixa de confirmação antes de salvar.")
                else:
                    nova_img = salvar_imagem_upload(foto_edit, royal_para_busca, nome_display=disp_existente) if foto_edit else None
                    ok_upd = atualizar_estoque_existente(
                        nome_display=disp_existente,
                        filial=filial_est,
                        novo_saldo=int(novo_saldo_previsto),
                        novo_codigo_royal=royal_edit,
                        caminho_imagem=nova_img,
                        observacao=obs_est,
                        tipo_operacao_label=label_op_est,
                        data_vencimento=novo_venc_est,
                        novo_grupo=grupo_est_final
                    )
                    if ok_upd:
                        st.session_state["msg_estoque_atualizado"] = (
                            f"✅ Atualizado! '{disp_existente}' em {filial_est}: "
                            f"{saldo_atual_est} → {int(novo_saldo_previsto)}."
                        )
                    st.session_state["manter_expander_estoque"] = True
                    st.rerun()

    with aba_del_disp:
        if not lista_displays:
            st.info("Nenhum display ou amostra cadastrado para excluir.")
        else:
            disp_excluir = st.selectbox("Escolha o display ou amostra para apagar:", lista_displays, key="disp_del_sel")
            item_del = obter_item_display(dados_displays, disp_excluir) or {}
            saldos_del = item_del.get("saldos_por_filial", {})
            resumo_del_str = ", ".join([f"{fl}: {int(saldos_del.get(fl, 0))}" for fl in TODAS_FILIAIS])
            st.caption(f"Cód. Royal: `{item_del.get('codigo_royal', '-') or '-'}` | Saldos: {resumo_del_str}")

            obs_del = st.text_input("Motivo da exclusão (Opcional):", placeholder="Ex: Cadastro duplicado / amostra encerrada", key="obs_del_json")
            confirmar_del = st.checkbox("Confirmo que desejo excluir permanentemente este item do cadastro", key="conf_del_disp")

            if st.button("🗑️ Apagar Display / Amostra", use_container_width=True, key="btn_apagar_disp"):
                if not confirmar_del:
                    st.warning("Marque a caixa de confirmação antes de apagar.")
                else:
                    ok_del, _ = excluir_display_json(disp_excluir, observacao=obs_del)
                    if ok_del:
                        st.session_state["msg_estoque_atualizado"] = f"🗑️ Item '{disp_excluir}' removido e salvo no GitHub!"
                    st.session_state["manter_expander_estoque"] = True
                    st.rerun()

    with aba_preset:
        st.caption("Variáveis disponíveis: `{codigo}`, `{cliente}`, `{endereco}`, `{filial}`, `{itens}`, `{observacao}`")
        titulos_presets = ["-- Novo Preset --"] + [p["titulo"] for p in presets_email]
        escolha_preset_edit = st.selectbox("Editar preset existente ou criar novo:", titulos_presets, key="preset_edit_sel")

        if escolha_preset_edit == "-- Novo Preset --":
            titulo_preset_input = st.text_input("Título do Preset:", placeholder="Ex: Envio promocional de vitrine", key="titulo_preset_novo")
            texto_preset_input = st.text_area(
                "Texto do E-mail:",
                value=(
                    "Por favor, quando possível, vai ter um pedido para este cliente:\n"
                    "<b>{codigo} - {cliente}</b>\n"
                    "<b>Endereço de Entrega:</b> {endereco}\n\n"
                    "Poderia enviar os itens abaixo com a carga por favor?\n"
                    "{itens}"
                ),
                height=160,
                key="texto_preset_novo"
            )
        else:
            preset_obj = next((p for p in presets_email if p["titulo"] == escolha_preset_edit), {"titulo": "", "texto": ""})
            titulo_preset_input = st.text_input("Título do Preset:", value=preset_obj["titulo"], key="titulo_preset_existente")
            texto_preset_input = st.text_area("Texto do E-mail:", value=preset_obj["texto"], height=160, key="texto_preset_existente")

        if st.button("💾 Salvar Preset de E-mail", use_container_width=True):
            if titulo_preset_input.strip() and texto_preset_input.strip():
                status_p, ok_p = upsert_preset_json(titulo_preset_input, texto_preset_input)
                if ok_p:
                    st.session_state["msg_estoque_atualizado"] = f"✅ Preset '{titulo_preset_input.strip()}' {status_p} e salvo!"
                st.session_state["manter_expander_estoque"] = True
                st.rerun()
            else:
                st.warning("Preencha o título e o texto do preset.")

if "manter_expander_estoque" in st.session_state:
    del st.session_state["manter_expander_estoque"]

if "manter_expander_nf" in st.session_state:
    del st.session_state["manter_expander_nf"]

# --- CONSULTA RÁPIDA DE AMOSTRAS, SAÍDAS E ENTRADAS (COM FILTRO POR DATA E EXPORTAÇÃO) ---
with st.expander("📊 Consultar Amostras, Saídas e Entradas (Por Data / Filial)"):
    aba_hist_am, aba_hist_saidas, aba_hist_entradas = st.tabs([
        "⏳ Amostras / Vencimentos",
        "📤 Histórico de Saídas",
        "📥 Histórico de Entradas / Ajustes"
    ])

    with aba_hist_am:
        if not amostras_monitoradas:
            st.info("Nenhuma amostra registrada ainda.")
        else:
            df_h_am = pd.DataFrame([{k: v for k, v in a.items() if k != "_dias"} for a in amostras_monitoradas])
            st.dataframe(df_h_am, use_container_width=True, hide_index=True)

    with aba_hist_saidas:
        if not saidas_atuais:
            st.info("Nenhuma saída real registrada ainda.")
        else:
            df_saidas = pd.DataFrame(saidas_atuais)

            f1, f2 = st.columns(2)
            with f1:
                filtro_filial = st.selectbox("Filtrar por Filial:", ["Todas"] + TODAS_FILIAIS, key="filtro_saida_filial")
            with f2:
                opcoes_disp_saida = sorted(df_saidas["display"].dropna().unique().tolist()) if "display" in df_saidas.columns else []
                filtro_display = st.selectbox("Filtrar por Display:", ["Todos"] + opcoes_disp_saida, key="filtro_saida_display")

            d1, d2 = st.columns(2)
            with d1:
                filtro_saida_dt_ini = st.date_input("Data Inicial:", value=None, format="DD/MM/YYYY", key="filtro_saida_dt_ini")
            with d2:
                filtro_saida_dt_fim = st.date_input("Data Final:", value=None, format="DD/MM/YYYY", key="filtro_saida_dt_fim")

            busca_texto = st.text_input("Buscar por Cód. Royal, Cliente ou ID do Recibo:", placeholder="Ex: 17129 ou PET MANIA", key="busca_saida_texto").strip().lower()

            df_filtrado = df_saidas.copy()
            if filtro_filial != "Todas" and "filial" in df_filtrado.columns:
                df_filtrado = df_filtrado[df_filtrado["filial"] == filtro_filial]
            if filtro_display != "Todos" and "display" in df_filtrado.columns:
                df_filtrado = df_filtrado[df_filtrado["display"] == filtro_display]

            df_filtrado = _filtrar_dataframe_por_periodo(df_filtrado, filtro_saida_dt_ini, filtro_saida_dt_fim, "data_hora")

            if busca_texto and not df_filtrado.empty:
                mask_s = (
                    df_filtrado.get("codigo_royal", pd.Series("", index=df_filtrado.index)).astype(str).str.lower().str.contains(busca_texto, na=False)
                    | df_filtrado.get("nome_cliente", pd.Series("", index=df_filtrado.index)).astype(str).str.lower().str.contains(busca_texto, na=False)
                    | df_filtrado.get("codigo_cliente", pd.Series("", index=df_filtrado.index)).astype(str).str.lower().str.contains(busca_texto, na=False)
                    | df_filtrado.get("id_recibo", pd.Series("", index=df_filtrado.index)).astype(str).str.lower().str.contains(busca_texto, na=False)
                )
                df_filtrado = df_filtrado[mask_s]

            total_qtd_saiu = int(df_filtrado["quantidade"].sum()) if not df_filtrado.empty and "quantidade" in df_filtrado.columns else 0
            st.caption(f"Registros encontrados: **{len(df_filtrado)}**  |  Total de unidades que saíram: **{total_qtd_saiu}**")

            colunas_exibir = [c for c in ["data_hora", "id_recibo", "grupo", "codigo_royal", "display", "quantidade", "filial", "codigo_cliente", "nome_cliente", "observacao"] if c in df_filtrado.columns]
            df_saida_final = df_filtrado[colunas_exibir].iloc[::-1] if colunas_exibir else df_filtrado.iloc[::-1]
            st.dataframe(df_saida_final, use_container_width=True, hide_index=True)
            _renderizar_botoes_exportacao(df_saida_final, "historico_saidas_displays", "exp_hist_saidas")

    with aba_hist_entradas:
        if not entradas_atuais:
            st.info("Nenhuma entrada ou ajuste registrado ainda.")
        else:
            df_entradas = pd.DataFrame(entradas_atuais)

            fe1, fe2 = st.columns(2)
            with fe1:
                filtro_ent_filial = st.selectbox("Filtrar por Filial:", ["Todas"] + TODAS_FILIAIS, key="filtro_ent_filial")
            with fe2:
                opcoes_disp_ent = sorted(df_entradas["display"].dropna().unique().tolist()) if "display" in df_entradas.columns else []
                filtro_ent_display = st.selectbox("Filtrar por Display:", ["Todos"] + opcoes_disp_ent, key="filtro_ent_display")

            de1, de2 = st.columns(2)
            with de1:
                filtro_ent_dt_ini = st.date_input("Data Inicial:", value=None, format="DD/MM/YYYY", key="filtro_ent_dt_ini")
            with de2:
                filtro_ent_dt_fim = st.date_input("Data Final:", value=None, format="DD/MM/YYYY", key="filtro_ent_dt_fim")

            busca_ent_texto = st.text_input("Buscar por Cód. Royal, Tipo ou Observação:", placeholder="Ex: ROYMMK2952 ou NF", key="busca_ent_texto").strip().lower()

            df_ent_filtrado = df_entradas.copy()
            if filtro_ent_filial != "Todas" and "filial" in df_ent_filtrado.columns:
                df_ent_filtrado = df_ent_filtrado[df_ent_filtrado["filial"] == filtro_ent_filial]
            if filtro_ent_display != "Todos" and "display" in df_ent_filtrado.columns:
                df_ent_filtrado = df_ent_filtrado[df_ent_filtrado["display"] == filtro_ent_display]

            df_ent_filtrado = _filtrar_dataframe_por_periodo(df_ent_filtrado, filtro_ent_dt_ini, filtro_ent_dt_fim, "data_hora")

            if busca_ent_texto and not df_ent_filtrado.empty:
                mask_e = (
                    df_ent_filtrado.get("codigo_royal", pd.Series("", index=df_ent_filtrado.index)).astype(str).str.lower().str.contains(busca_ent_texto, na=False)
                    | df_ent_filtrado.get("tipo_operacao", pd.Series("", index=df_ent_filtrado.index)).astype(str).str.lower().str.contains(busca_ent_texto, na=False)
                    | df_ent_filtrado.get("observacao", pd.Series("", index=df_ent_filtrado.index)).astype(str).str.lower().str.contains(busca_ent_texto, na=False)
                )
                df_ent_filtrado = df_ent_filtrado[mask_e]

            var_liquida = int(df_ent_filtrado["diferenca"].sum()) if not df_ent_filtrado.empty and "diferenca" in df_ent_filtrado.columns else 0
            st.caption(f"Registros encontrados: **{len(df_ent_filtrado)}**  |  Variação líquida de saldo: **{var_liquida:+d}**")

            colunas_ent_exibir = [c for c in ["data_hora", "tipo_operacao", "grupo", "codigo_royal", "display", "filial", "saldo_anterior", "diferenca", "saldo_novo", "observacao"] if c in df_ent_filtrado.columns]
            df_ent_final = df_ent_filtrado[colunas_ent_exibir].iloc[::-1] if colunas_ent_exibir else df_ent_filtrado.iloc[::-1]
            st.dataframe(df_ent_final, use_container_width=True, hide_index=True)
            _renderizar_botoes_exportacao(df_ent_final, "historico_entradas_displays", "exp_hist_entradas")

# --- SISTEMA DE BUSCA ---
cliente = None
codigo_int = None

st.subheader("1. Buscar Cliente")
tipo_busca = st.radio("Como deseja buscar?", ["Por Código", "Por Nome / Fantasia"], horizontal=True)

if tipo_busca == "Por Código":
    codigo_input = st.text_input("Digite o Código do Cliente (Apenas números):", placeholder="Ex: 17129")
    if codigo_input:
        if not codigo_input.isdigit():
            alerta_aviso("⚠️ Digite apenas números no código.")
        else:
            codigo_int = int(codigo_input)
            cliente_linha = df_clientes[df_clientes['CÓDIGO'] == codigo_int]
            if cliente_linha.empty:
                alerta_erro("❌ Cliente não encontrado. Verifique o código.")
            else:
                cliente = cliente_linha.iloc[0]

elif tipo_busca == "Por Nome / Fantasia":
    nome_input = st.text_input("Digite parte do Nome ou Fantasia:", placeholder="Ex: PET MANIA")
    if nome_input:
        mask = df_clientes['NOME'].astype(str).str.contains(nome_input, case=False, na=False) | \
               df_clientes['NOME FANTASIA'].astype(str).str.contains(nome_input, case=False, na=False)
        resultados = df_clientes[mask]
        
        if resultados.empty:
            alerta_erro("❌ Nenhum cliente encontrado com esse nome.")
        else:
            opcoes = ["-- Selecione o cliente na lista --"] + resultados.apply(lambda row: f"{row['CÓDIGO']} - {row['NOME']} ({row['CIDADE']}/{row['UF']})", axis=1).tolist()
            cliente_selecionado = st.selectbox("Selecione o cliente correto:", opcoes)
            
            if cliente_selecionado != "-- Selecione o cliente na lista --":
                codigo_int = int(cliente_selecionado.split(" - ")[0])
                cliente = df_clientes[df_clientes['CÓDIGO'] == codigo_int].iloc[0]

# --- PROCESSAMENTO APÓS ENCONTRAR O CLIENTE ---
if cliente is not None and codigo_int is not None:
    nome_formatado_cliente = str(cliente["NOME"]).strip()
    endereco_completo = f"{cliente.get('ENDEREÇO', '-')}, {cliente.get('BAIRRO', '-')} - {cliente.get('CIDADE', '-')} / {cliente.get('UF', '-')}"
    uf_cliente = str(cliente.get('UF', '')).strip().upper()
    
    alerta_sucesso("✅ Cliente Encontrado!")
    with st.container():
        st.markdown(f"""
        **Código:** {codigo_int}  
        **Nome:** {nome_formatado_cliente}  
        **Fantasia:** {cliente.get('NOME FANTASIA', '-')}  
        **UF:** {uf_cliente}  
        **Endereço Completo:** {endereco_completo}
        """)
    st.divider()

    st.subheader("2. Detalhes do Envio")
    
    if uf_cliente == 'MG':
        opcoes_filial = ["Juiz de Fora", "Poços de Caldas"]
    elif uf_cliente == 'SP':
        opcoes_filial = ["São João da Boa Vista", "São José do Rio Preto"]
    else:
        opcoes_filial = TODAS_FILIAIS

    filial_selecionada = st.selectbox("Selecione a Filial de Faturamento:", opcoes_filial)

    displays_escolhidos = st.multiselect(
        "Selecione um ou mais materiais para enviar:",
        options=lista_displays,
        default=[]
    )

    itens_solicitados = []
    for nome_disp in displays_escolhidos:
        item_obj = obter_item_display(dados_displays, nome_disp) or {}
        royal_d = str(item_obj.get("codigo_royal", "") or "").strip().upper()
        grupo_d = _normalizar_grupo(item_obj.get("grupo", ""), nome_item=nome_disp, cod_mestre=royal_d)
        saldo_d = obter_saldo_display(dados_displays, nome_disp, filial_selecionada)
        img_d = _resolver_imagem_por_codigo_royal(royal_d, nome_display=nome_disp)
        venc_d = item_obj.get("data_vencimento", "")
        _, prazo_d = _status_vencimento(venc_d)
        info_prazo_txt = f" | Venc: {venc_d} ({prazo_d})" if venc_d else ""

        col_d1, col_d2, col_d3 = st.columns([3, 1, 1])
        with col_d1:
            st.markdown(f"**{nome_disp}**  \nGrupo: `{grupo_d}` | Cód. Royal: `{royal_d or '-'}` | Saldo em {filial_selecionada}: **{saldo_d}**{info_prazo_txt}")
        with col_d2:
            qtd_item = st.number_input("Qtd:", min_value=1, step=1, value=1, key=f"qtd_{_slug_arquivo(nome_disp)}")
        with col_d3:
            if img_d and os.path.exists(img_d):
                st.image(img_d, width=70)

        if saldo_d < int(qtd_item):
            alerta_aviso(f"⚠️ Saldo insuficiente para '{nome_disp}' em {filial_selecionada} (Saldo: {saldo_d} | Qtd: {int(qtd_item)}).")

        itens_solicitados.append({
            "nome": nome_disp,
            "codigo_royal": royal_d,
            "grupo": grupo_d,
            "quantidade": int(qtd_item),
            "saldo_atual": saldo_d,
            "imagem": img_d
        })

    titulos_disponiveis = [p["titulo"] for p in presets_email]
    preset_selecionado_titulo = st.selectbox("Preset de Texto do E-mail:", titulos_disponiveis, key="preset_envio_sel")
    preset_base_texto = next((p["texto"] for p in presets_email if p["titulo"] == preset_selecionado_titulo), "")

    observacao = st.text_input("📝 Observações para a logística (Opcional):", placeholder="Ex: Entregar apenas no período da tarde")
    
    modo_envio = st.radio("Selecione o Modo de Envio:", [
        "🚀 Envio Real (Valendo)",
        "📢 Teste para a Filial (Para a filial - com aviso de IGNORAR)",
        "🔒 Teste Fechado (Só para mim - com aviso)"
    ])
    
    emails_filial_base = EMAILS_FILIAIS[filial_selecionada].copy()
    cc_base = MEUS_EMAILS.copy()
    if filial_selecionada == "Poços de Caldas":
        cc_base.append("financeiro@minassal.com.br")
        
    if modo_envio == "🔒 Teste Fechado (Só para mim - com aviso)":
        display_to = MEUS_EMAILS.copy()
        display_cc = []
    else:
        display_to = emails_filial_base
        display_cc = cc_base
        
    st.info(f"**Destinatários Principais (Para):**\n\n{', '.join(display_to)}\n\n**Em Cópia (CC):**\n\n{', '.join(display_cc) if display_cc else 'Nenhuma'}")
    
    if st.button("3. Gerar e Enviar E-mail"):
        if not itens_solicitados:
            alerta_aviso("⚠️ Selecione pelo menos um material antes de gerar e enviar.")
        elif "EMAIL_REMETENTE" not in st.secrets or "SENHA_REMETENTE" not in st.secrets:
            alerta_erro("❌ Credenciais (Secrets) não cadastradas no Streamlit.")
        else:
            with st.spinner("Gerando recibo, disparando e-mail e salvando no GitHub..."):
                pdf = ReciboPDF()
                
                pdf.add_page()
                agora = agora_br()
                data_hora = agora.strftime("%d/%m/%Y %H:%M")
                id_recibo = agora.strftime("%y%m%d%H%M%S") 
                pdf.criar_via('VIA CLIENTE', cliente, id_recibo, data_hora, filial_selecionada, itens_solicitados)
                
                pdf.add_page()
                pdf.criar_via('VIA MINASSAL', cliente, id_recibo, data_hora, filial_selecionada, itens_solicitados)
                
                nome_arquivo = f"Recibo_{codigo_int}.pdf"
                pdf.output(nome_arquivo)

                nomes_resumo = ", ".join([f"{it['quantidade']}x {it['nome'].lower()}" for it in itens_solicitados])
                assunto = f'Envio de {nomes_resumo} para o cliente "{nome_formatado_cliente} - {endereco_completo}"'
                
                is_test = modo_envio != "🚀 Envio Real (Valendo)"
                
                sucesso = enviar_email_gmail(
                    destinatarios=display_to, 
                    cc_list=display_cc, 
                    assunto=assunto, 
                    nome_cliente=nome_formatado_cliente,
                    codigo_cliente=codigo_int,
                    endereco_completo=endereco_completo,
                    filial=filial_selecionada,
                    caminho_pdf=nome_arquivo, 
                    itens_solicitados=itens_solicitados,
                    preset_texto=preset_base_texto,
                    observacao=observacao, 
                    is_test=is_test
                )

                if os.path.exists(nome_arquivo):
                    try:
                        os.remove(nome_arquivo)
                    except OSError:
                        pass
                
                if sucesso:
                    if modo_envio == "🔒 Teste Fechado (Só para mim - com aviso)":
                        alerta_sucesso("✅ TESTE FECHADO: Recibo gerado e e-mail enviado APENAS para os seus e-mails (saldo não alterado).")
                    elif modo_envio == "📢 Teste para a Filial (Para a filial - com aviso de IGNORAR)":
                        alerta_sucesso(f"✅ TESTE PARA A FILIAL: E-mail enviado para ({filial_selecionada}) com o AVISO DE TESTE no assunto e corpo (saldo não alterado).")
                    else:
                        ok_persistencia, resumo_saldos = processar_envio_real_em_lote(
                            itens_solicitados=itens_solicitados,
                            filial_selecionada=filial_selecionada,
                            data_hora=data_hora,
                            id_recibo=id_recibo,
                            codigo_cliente=codigo_int,
                            nome_cliente=nome_formatado_cliente,
                            observacao=observacao
                        )
                        if ok_persistencia:
                            alerta_sucesso(
                                f"✅ ENVIO REAL CONCLUÍDO E SALVO NO GITHUB! Saídas registradas para ({filial_selecionada}) — "
                                f"{' | '.join(resumo_saldos)}."
                            )
                        else:
                            alerta_aviso(
                                f"⚠️ E-mail enviado, mas houve alerta ao salvar no GitHub. Verifique os Secrets e o status acima — "
                                f"{' | '.join(resumo_saldos)}."
                            )
