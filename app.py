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
import gzip
import shutil
import tempfile
import unicodedata
import copy
import hashlib
from concurrent.futures import ThreadPoolExecutor
from difflib import SequenceMatcher
import requests
import smtplib
from email.mime.multipart import MIMEMultipart
from email.mime.base import MIMEBase
from email.mime.text import MIMEText
from email.mime.image import MIMEImage
from email import encoders

st.set_page_config(page_title="Emissão de Recibos MPDV", layout="centered")

PASTA_APP = os.path.dirname(os.path.abspath(__file__))

def _caminho_local(caminho_arquivo):
    if os.path.isabs(caminho_arquivo):
        return caminho_arquivo
    return os.path.join(PASTA_APP, caminho_arquivo.lstrip("./"))

TZ_BR = ZoneInfo("America/Sao_Paulo")

def agora_br():
    return datetime.now(TZ_BR)

# --- PALETAS DE CORES (TRAVADO NO ROXO ATÉ MUDAR) ---
PALETAS_CORES = {
    "Roxo": {
        "primaria": "#6A1B9A",
        "hover": "#4A148C",
        "tab_ativa": "#6A1B9A",
        "alerta_bg": "#F3E5F5",
        "alerta_txt": "#4A148C",
        "card_borda": "#CE93D8",
    },
    "Vermelho MPDV": {
        "primaria": "#D32F2F",
        "hover": "#B71C1C",
        "tab_ativa": "#D32F2F",
        "alerta_bg": "#EBF3FA",
        "alerta_txt": "#0D3B66",
        "card_borda": "#EF9A9A",
    },
    "Azul Royal": {
        "primaria": "#1565C0",
        "hover": "#0D47A1",
        "tab_ativa": "#1565C0",
        "alerta_bg": "#E3F2FD",
        "alerta_txt": "#0D47A1",
        "card_borda": "#90CAF9",
    },
    "Verde Esmeralda": {
        "primaria": "#2E7D32",
        "hover": "#1B5E20",
        "tab_ativa": "#2E7D32",
        "alerta_bg": "#E8F5E9",
        "alerta_txt": "#1B5E20",
        "card_borda": "#A5D6A7",
    },
}

if "cor_tema_travada" not in st.session_state:
    st.session_state["cor_tema_travada"] = "Roxo"

cor_nome_ativa = st.session_state.get("cor_tema_travada", "Roxo")
paleta_ativa = PALETAS_CORES.get(cor_nome_ativa, PALETAS_CORES["Roxo"])

def aplicar_estilo_tema(paleta):
    p_cor = paleta["primaria"]
    h_cor = paleta["hover"]
    t_cor = paleta["tab_ativa"]
    a_bg = paleta["alerta_bg"]
    a_txt = paleta["alerta_txt"]
    c_borda = paleta["card_borda"]

    st.markdown(f"""
        <style>
        .stApp {{ background-color: #FFFFFF !important; color: #111111 !important; }}
        h1, h2, h3, h4, p, label, .stMarkdown, .stMarkdown p, .stMarkdown span, .stMarkdown li {{
            color: #111111 !important;
        }}

        div[data-baseweb="select"] > div,
        div[data-baseweb="select"] span,
        input,
        textarea,
        div[data-testid="stNumberInput"] input,
        div[data-testid="stDateInput"] input {{
            background-color: #FFFFFF !important;
            color: #111111 !important;
            border: 1px solid #BDBDBD !important;
        }}

        ul[data-baseweb="menu"] {{ background-color: #FFFFFF !important; }}
        li[data-baseweb="menu-item"], li[data-baseweb="menu-item"] * {{
            color: #111111 !important;
            background-color: #FFFFFF !important;
        }}

        div.stButton > button,
        div.stDownloadButton > button {{
            background-color: {p_cor} !important;
            border: none !important;
            font-weight: bold;
        }}
        div.stButton > button *,
        div.stDownloadButton > button * {{ color: #FFFFFF !important; }}
        div.stButton > button:hover,
        div.stDownloadButton > button:hover {{ background-color: {h_cor} !important; }}

        div[data-testid="stCheckbox"] label,
        div[data-testid="stCheckbox"] span,
        div[role="radiogroup"] label,
        div[role="radiogroup"] span {{
            color: #111111 !important;
        }}

        div[data-testid="stExpander"] details,
        div[data-testid="stExpander"] summary,
        div[data-testid="stExpander"] summary * {{
            background-color: #F4F6F8 !important;
            color: #111111 !important;
        }}

        button[data-baseweb="tab"] {{
            background-color: #F4F6F8 !important;
            color: #111111 !important;
            border-radius: 6px 6px 0 0 !important;
        }}
        button[data-baseweb="tab"][aria-selected="true"] {{
            background-color: #FFFFFF !important;
            color: {t_cor} !important;
            font-weight: bold !important;
            border-bottom: 2px solid {t_cor} !important;
        }}

        div[data-testid="stAlert"],
        div[data-testid="stAlert"] * {{
            background-color: {a_bg} !important;
            color: {a_txt} !important;
        }}

        div[data-testid="stFileUploaderDropzone"] {{
            background-color: #F8F9FA !important;
            border: 1px dashed #9E9E9E !important;
            color: #111111 !important;
        }}
        div[data-testid="stFileUploaderDropzone"] *,
        div[data-testid="stFileUploaderDropzone"] small,
        div[data-testid="stFileUploaderDropzone"] span {{
            color: #111111 !important;
        }}
        div[data-testid="stFileUploaderDropzone"] button {{
            background-color: #FFFFFF !important;
            color: #111111 !important;
            border: 1px solid #9E9E9E !important;
        }}

        .card-filial-mpdv {{
            background-color: #FAF8FC;
            border: 1px solid {c_borda};
            border-left: 4px solid {p_cor};
            border-radius: 8px;
            padding: 10px 12px;
            margin-bottom: 8px;
        }}

        .rodape-mpdv {{
            margin-top: 42px;
            padding-top: 12px;
            border-top: 1px solid #EAECEF;
            text-align: center;
            font-size: 11px !important;
            color: #777777 !important;
        }}
        .rodape-mpdv * {{
            font-size: 11px !important;
            color: #777777 !important;
        }}
        </style>
    """, unsafe_allow_html=True)

aplicar_estilo_tema(paleta_ativa)

# --- FUNÇÕES DE ALERTA PERSONALIZADAS ---
def alerta_sucesso(texto):
    st.markdown(f'<div style="background-color: #E8F5E9; padding: 12px; border-radius: 5px; border-left: 5px solid #4CAF50; color: #1B5E20; font-weight: bold; margin-bottom: 15px;">{texto}</div>', unsafe_allow_html=True)

def alerta_aviso(texto):
    st.markdown(f'<div style="background-color: #FFF3E0; padding: 12px; border-radius: 5px; border-left: 5px solid #FF9800; color: #E65100; font-weight: bold; margin-bottom: 15px;">{texto}</div>', unsafe_allow_html=True)

def alerta_erro(texto):
    st.markdown(f'<div style="background-color: #FFEBEE; padding: 12px; border-radius: 5px; border-left: 5px solid #F44336; color: #B71C1C; font-weight: bold; margin-bottom: 15px;">{texto}</div>', unsafe_allow_html=True)

def renderizar_rodape():
    st.markdown(
        '<div class="rodape-mpdv">Desenvolvido por Benedito Bandola</div>',
        unsafe_allow_html=True
    )


# --- 1. E-MAILS E CONFIGURAÇÕES ---
EMAILS_FILIAIS = {
    "São João da Boa Vista": ["faturamentosjbv@minassal.com.br", "patricia.anunciacao@minassal.com.br"],
    "São José do Rio Preto": ["faturamentosjrp@minassal.com.br"],
    "Poços de Caldas": ["faturamentopc2@minassal.com.br"],
    "Juiz de Fora": ["faturamentojf@minassal.com.br"]
}

TODAS_FILIAIS = list(EMAILS_FILIAIS.keys())

COORDENADAS_CIDADES_FALLBACK = {
    "SAO JOAO DA BOA VISTA": (-21.9692, -46.7978),
    "SAO JOSE DO RIO PRETO": (-20.8113, -49.3758),
    "POCOS DE CALDAS": (-21.7878, -46.5614),
    "JUIZ DE FORA": (-21.7642, -43.3503),
    "SAO PAULO": (-23.5505, -46.6333),
    "RIBEIRAO PRETO": (-21.1775, -47.8103),
    "BELO HORIZONTE": (-19.9167, -43.9345),
    "CAMPINAS": (-22.9099, -47.0626),
    "CURITIBA": (-25.4284, -49.2733),
}

MEUS_EMAILS = [
    "beneditobandola@gmail.com",
    "benedito.bandola@minassal.com.br"
]

ARQUIVO_JSON_DISPLAYS = "displays.json"
ARQUIVO_JSON_SAIDAS = "saidas_displays.json"
ARQUIVO_JSON_ENTRADAS = "entradas_displays.json"
ARQUIVO_JSON_NOTAS = "notas_fiscais.json"
ARQUIVO_JSON_PRESETS = "presets_email.json"
ARQUIVO_JSON_COORDENADAS = "coordenadas_clientes.json"
ARQUIVO_XLSX_COORDENADAS = "clientes com coordenadas.xlsx"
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
    if g and g.lower() not in ("outro", "nenhum", "sem grupo", "-", "manter atual"):
        return g.title() if g.lower() in ("royal", "mars") else g.upper()

    combinado = f"{nome_item} {cod_mestre} {forn}".upper()
    if "ROYAL" in combinado or combinado.strip().startswith("ROY"):
        return "Royal"
    if "MARS" in combinado:
        return "Mars"
    return "Geral"


# --- DETECÇÃO DE NOMES PARECIDOS ---
def _palavras_chave_nome(texto):
    limpo = unicodedata.normalize("NFKD", str(texto or ""))
    limpo = "".join(ch for ch in limpo if not unicodedata.combining(ch)).upper()
    limpo = re.sub(r"[^A-Z0-9]+", " ", limpo).strip()
    ignorar = {"DE", "DA", "DO", "DAS", "DOS", "PARA", "COM", "EM", "E", "DISPLAY", "AM", "AMOSTRA"}
    return [p for p in limpo.split() if len(p) >= 2 and p not in ignorar]

def _normalizar_texto_similaridade(texto):
    sem_acentos = unicodedata.normalize("NFKD", str(texto or ""))
    sem_acentos = "".join(ch for ch in sem_acentos if not unicodedata.combining(ch)).upper()
    sem_acentos = re.sub(r"^(AM|AMOSTRA)\s+", "", sem_acentos)
    return re.sub(r"[^A-Z0-9]+", " ", sem_acentos).strip()

def buscar_nomes_parecidos(nome_candidato, lista_nomes_existentes, limite_score=0.62, max_resultados=4):
    cand_upper = str(nome_candidato or "").strip().upper()
    cand_norm = _normalizar_texto_similaridade(cand_upper)
    if not cand_norm or len(cand_norm) < 3:
        return []

    cand_tokens = set(_palavras_chave_nome(cand_upper))
    candidatos = []

    for nome_ex in lista_nomes_existentes:
        ex_upper = str(nome_ex or "").strip().upper()
        if not ex_upper or ex_upper == cand_upper:
            continue
        ex_norm = _normalizar_texto_similaridade(ex_upper)
        if not ex_norm:
            continue

        ratio = SequenceMatcher(None, cand_norm, ex_norm).ratio()
        ex_tokens = set(_palavras_chave_nome(ex_upper))
        inter = len(cand_tokens & ex_tokens)
        union = len(cand_tokens | ex_tokens)
        jaccard = (inter / union) if union else 0.0
        contido = (cand_norm in ex_norm or ex_norm in cand_norm) and min(len(cand_norm), len(ex_norm)) >= 5

        score = max(ratio, (ratio * 0.5 + jaccard * 0.5) if inter >= 1 else ratio)
        if contido:
            score = max(score, 0.78)

        if score >= limite_score or (inter >= 2 and ratio >= 0.48):
            candidatos.append((score, ex_upper))

    candidatos.sort(key=lambda x: x[0], reverse=True)
    return [nome for _, nome in candidatos[:max_resultados]]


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


# --- GEOCODIFICAÇÃO, PLANILHA DE COORDENADAS E JSON DEDICADO ---
def _chave_cidade_normalizada(cidade, uf=""):
    c_norm = unicodedata.normalize("NFKD", str(cidade or ""))
    c_norm = "".join(ch for ch in c_norm if not unicodedata.combining(ch)).upper().strip()
    c_norm = re.sub(r"\s+", " ", c_norm)
    return c_norm

def _converter_float_coordenada(val):
    if val is None or (isinstance(val, float) and pd.isna(val)):
        return None
    txt = str(val).replace(",", ".").strip()
    if not txt:
        return None
    try:
        return float(txt)
    except ValueError:
        return None

@st.cache_data(ttl=60, show_spinner=False)
def carregar_coordenadas_clientes_xlsx(caminho_xlsx=ARQUIVO_XLSX_COORDENADAS):
    caminho_real = _caminho_local(caminho_xlsx)
    if not os.path.exists(caminho_real):
        return {}, "arquivo_nao_encontrado"
    try:
        xls = pd.ExcelFile(caminho_real, engine="openpyxl")
        nome_aba = "Sheet1" if "Sheet1" in xls.sheet_names else xls.sheet_names[0]
        df_c = pd.read_excel(caminho_real, sheet_name=nome_aba, engine="openpyxl")
        df_c.columns = df_c.columns.str.strip()
        if "CODIGO" not in df_c.columns or "LATITUDE" not in df_c.columns or "LONGITUDE" not in df_c.columns:
            return {}, "colunas_ausentes"

        mapa_coords = {}
        for _, row in df_c.iterrows():
            cod_raw = row.get("CODIGO")
            lat_v = _converter_float_coordenada(row.get("LATITUDE"))
            lon_v = _converter_float_coordenada(row.get("LONGITUDE"))
            if pd.notna(cod_raw) and lat_v is not None and lon_v is not None:
                try:
                    cod_int = int(float(str(cod_raw).strip()))
                    mapa_coords[cod_int] = (lat_v, lon_v)
                except ValueError:
                    continue
        return mapa_coords, "ok"
    except Exception as e:
        return {}, f"erro_leitura: {e}"

@st.cache_data(ttl=86400, show_spinner=False)
def _geocodificar_endereco_cache(consulta_texto):
    txt = str(consulta_texto or "").strip()
    if not txt:
        return None
    try:
        resp = requests.get(
            "https://nominatim.openstreetmap.org/search",
            params={"q": txt, "format": "json", "limit": 1, "countrycodes": "br"},
            headers={"User-Agent": "EmissaoRecibosMPDV/1.0"},
            timeout=6
        )
        if resp.status_code == 200:
            arr = resp.json()
            if isinstance(arr, list) and arr:
                lat = float(arr[0].get("lat"))
                lon = float(arr[0].get("lon"))
                return (lat, lon)
    except Exception:
        pass
    return None

def obter_coordenadas_ponto(endereco="", bairro="", cidade="", uf="", permitir_rede=False):
    c_norm = _chave_cidade_normalizada(cidade, uf)
    if c_norm in COORDENADAS_CIDADES_FALLBACK and not endereco.strip():
        return COORDENADAS_CIDADES_FALLBACK[c_norm], "Cidade/Filial"

    if permitir_rede:
        partes = [p.strip() for p in [endereco, bairro, cidade, uf, "Brasil"] if str(p or "").strip()]
        if partes:
            coord = _geocodificar_endereco_cache(", ".join(partes))
            if coord:
                return coord, "Endereço exato"

    if c_norm in COORDENADAS_CIDADES_FALLBACK:
        return COORDENADAS_CIDADES_FALLBACK[c_norm], "Cidade (aproximado)"

    if permitir_rede and cidade.strip():
        coord_cid = _geocodificar_endereco_cache(f"{cidade.strip()}, {uf.strip()}, Brasil")
        if coord_cid:
            return coord_cid, "Cidade"

    return None, "Sem coordenada"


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


# --- DOWNLOAD DO XML DA NF-E PELA CHAVE COM CERTIFICADO A1 (SEFAZ DF-e) ---
def _validar_chave_nfe_dv(chave_raw):
    """Valida 44 dígitos + dígito verificador módulo 11. Retorna (chave, erro)."""
    chave = re.sub(r"\D+", "", str(chave_raw or ""))
    if len(chave) != 44:
        return "", "A chave de acesso da NF-e deve conter exatamente 44 dígitos numéricos."
    soma = 0
    peso = 2
    for digito in reversed(chave[:43]):
        soma += int(digito) * peso
        peso = peso + 1 if peso < 9 else 2
    resto = soma % 11
    dv_calculado = 0 if resto in (0, 1) else 11 - resto
    if dv_calculado != int(chave[43]):
        return "", "O dígito verificador da chave não confere. Confira se copiou a chave inteira, sem trocar nenhum número."
    return chave, ""

def _extrair_cnpj_do_certificado(certificado):
    # Procura o CNPJ de 14 dígitos dentro do certificado ICP-Brasil:
    # 1) SAN otherName OID 2.16.76.1.3.3 (campo oficial do CNPJ);
    # 2) serialNumber do subject; 3) CN no formato "EMPRESA:CNPJ".
    try:
        from cryptography.x509 import SubjectAlternativeName, OtherName
        from cryptography.x509.oid import ObjectIdentifier
        san = certificado.extensions.get_extension_for_class(SubjectAlternativeName).value
        for nome in san.get_values_for_type(OtherName):
            if nome.type_id == ObjectIdentifier("2.16.76.1.3.3"):
                digitos = re.sub(r"\D", "", nome.value.decode("latin1", "ignore"))
                if len(digitos) >= 14:
                    return digitos[-14:]
    except Exception:
        pass
    for atributo in certificado.subject:
        digitos = re.sub(r"\D", "", str(atributo.value))
        if len(digitos) == 14:
            return digitos
        if ":" in str(atributo.value):
            digitos = re.sub(r"\D", "", str(atributo.value).split(":")[-1])
            if len(digitos) == 14:
                return digitos
    return ""

def _baixar_xml_nfe_pela_chave(chave, cert_bytes, senha_cert):
    """Baixa o XML completo da NF-e na Distribuição DF-e da SEFAZ.
    Retorna (bytes_do_xml, "") ou (None, mensagem_de_erro).
    A senha e os bytes do certificado são usados só nesta chamada,
    em memória; nada é gravado em arquivo, json, GitHub ou log."""
    try:
        from cryptography.hazmat.primitives.serialization import (
            Encoding, PrivateFormat, NoEncryption, pkcs12,
        )
    except ImportError:
        return None, (
            "Falta a biblioteca 'cryptography' no servidor. Adicione a linha "
            "cryptography no arquivo requirements.txt do app no Streamlit Cloud "
            "e reinicie o app (Reboot)."
        )
    try:
        chave_privada, certificado, cadeia = pkcs12.load_key_and_certificates(
            cert_bytes, senha_cert.encode("utf-8")
        )
    except ValueError:
        return None, "Certificado inválido ou senha do certificado errada. Confira e tente de novo."
    if chave_privada is None or certificado is None:
        return None, "Esse arquivo não contém chave privada de certificado A1. Selecione o arquivo .pfx da empresa."
    # O CNPJ interessado tem que ser o da empresa dona do certificado
    # (destinatária da nota), NÃO o que está na chave, que é o do
    # emitente/fornecedor. Usar o da chave gera o cStat 593 da SEFAZ.
    # Como o certificado é um só para matriz e filiais (mesmo CNPJ-base),
    # ele serve para baixar notas de qualquer filial.
    cnpj_interessado = _extrair_cnpj_do_certificado(certificado)
    if not cnpj_interessado:
        return None, "Não consegui ler o CNPJ dentro do certificado. Confira se é o certificado A1 da empresa."
    cuf_autor = chave[:2]
    envelope = (
        '<?xml version="1.0" encoding="utf-8"?>'
        '<soap12:Envelope xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance" '
        'xmlns:xsd="http://www.w3.org/2001/XMLSchema" '
        'xmlns:soap12="http://www.w3.org/2003/05/soap-envelope">'
        '<soap12:Body>'
        '<nfeDistDFeInteresse xmlns="http://www.portalfiscal.inf.br/nfe/wsdl/NFeDistribuicaoDFe">'
        '<nfeDadosMsg>'
        '<distDFeInt xmlns="http://www.portalfiscal.inf.br/nfe" versao="1.01">'
        '<tpAmb>1</tpAmb>'
        f'<cUFAutor>{cuf_autor}</cUFAutor>'
        f'<CNPJ>{cnpj_interessado}</CNPJ>'
        f'<consChNFe><chNFe>{chave}</chNFe></consChNFe>'
        '</distDFeInt>'
        '</nfeDadosMsg>'
        '</nfeDistDFeInteresse>'
        '</soap12:Body>'
        '</soap12:Envelope>'
    )
    pasta_temp = tempfile.mkdtemp(prefix="nfe_cert_")
    arq_cert = os.path.join(pasta_temp, "cert.pem")
    arq_chave = os.path.join(pasta_temp, "key.pem")
    try:
        with open(arq_cert, "wb") as f:
            f.write(certificado.public_bytes(Encoding.PEM))
            for extra in (cadeia or []):
                f.write(extra.public_bytes(Encoding.PEM))
        with open(arq_chave, "wb") as f:
            f.write(chave_privada.private_bytes(Encoding.PEM, PrivateFormat.TraditionalOpenSSL, NoEncryption()))
        try:
            os.chmod(arq_chave, 0o600)
        except Exception:
            pass
        try:
            resposta = requests.post(
                "https://www1.nfe.fazenda.gov.br/NFeDistribuicaoDFe/NFeDistribuicaoDFe.asmx",
                data=envelope.encode("utf-8"),
                headers={
                    "Content-Type": "application/soap+xml; charset=utf-8",
                    "SOAPAction": "http://www.portalfiscal.inf.br/nfe/wsdl/NFeDistribuicaoDFe/nfeDistDFeInteresse",
                },
                cert=(arq_cert, arq_chave),
                timeout=60,
            )
        except requests.exceptions.SSLError:
            return None, "A SEFAZ recusou a conexão com esse certificado. Confira se é o A1 da empresa dona da nota e se ele está válido."
        except requests.exceptions.RequestException as e:
            return None, f"Falha de conexão com a SEFAZ: {e}"
    finally:
        shutil.rmtree(pasta_temp, ignore_errors=True)
    if resposta.status_code != 200:
        return None, f"A SEFAZ respondeu com erro HTTP {resposta.status_code}. Tente novamente em alguns minutos."
    try:
        raiz = ET.fromstring(resposta.content)
    except Exception:
        return None, "A SEFAZ respondeu algo que não consegui ler. Tente novamente em alguns minutos."

    def _texto_local(tag_alvo):
        for el in raiz.iter():
            if el.tag.split("}")[-1] == tag_alvo and (el.text or "").strip():
                return (el.text or "").strip()
        return ""

    cstat = _texto_local("cStat")
    xmotivo = _texto_local("xMotivo")
    if cstat == "137":
        return None, "A SEFAZ não localizou documento para essa chave com esse certificado (cStat 137). Confira a chave e se o certificado é da empresa envolvida na nota."
    if cstat == "656":
        return None, "Consumo indevido na SEFAZ (cStat 656): muitas consultas seguidas. Aguarde cerca de 1 hora antes de tentar de novo."
    if cstat == "593":
        return None, "A SEFAZ recusou porque o CNPJ consultado difere do CNPJ do certificado (cStat 593). Confira se o certificado é o da empresa destinatária da nota."
    if cstat != "138":
        return None, f"A SEFAZ retornou cStat {cstat or '?'}: {xmotivo or 'sem detalhe'}"
    for doc in raiz.iter():
        if doc.tag.split("}")[-1] != "docZip" or not doc.text:
            continue
        try:
            conteudo = gzip.decompress(base64.b64decode(doc.text.strip()))
        except Exception:
            continue
        if b"infNFe" in conteudo:
            return conteudo, ""
    return None, (
        "A SEFAZ retornou só o resumo da nota, sem o XML completo. Isso acontece "
        "quando ainda falta a manifestação do destinatário (ciência/confirmação "
        "da operação) para liberar o XML."
    )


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
    caminho_final = _caminho_local(caminho_arquivo)
    pasta = os.path.dirname(caminho_final)
    if pasta:
        os.makedirs(pasta, exist_ok=True)
    tmp_path = f"{caminho_final}.{os.getpid()}.tmp"
    with open(tmp_path, "wb") as f:
        f.write(conteudo_bytes)
        f.flush()
        os.fsync(f.fileno())
    os.replace(tmp_path, caminho_final)

def _enviar_bytes_github(caminho_repo, conteudo_bytes, mensagem_commit, tentativas=3, _config=None, _session=None):
    token, repo, branch = _config if _config is not None else _github_config()
    if not token or not repo:
        return False, "GITHUB_TOKEN ou GITHUB_REPO não configurados nos Secrets."

    caminho_api = caminho_repo.replace("\\", "/").lstrip("./")
    url = f"https://api.github.com/repos/{repo}/contents/{caminho_api}"
    headers = _github_headers(token)
    session = _session if _session is not None else _get_http_session()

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

# Cache dos JSONs na sessão: evita reler do GitHub a cada rerun (digitar/clicar).
# Guardamos cópia profunda e devolvemos cópia profunda, para quem chama poder
# mutar os dados sem contaminar o cache. Mesmo prazo de frescor de antes (120s).
_CACHE_JSON_TTL_SEG = 120

def _cache_json_sessao():
    return st.session_state.setdefault("_cache_json_sessao", {})

def _cache_json_guardar(caminho_arquivo, dados):
    _cache_json_sessao()[caminho_arquivo] = (time.time(), copy.deepcopy(dados))

def _cache_json_obter(caminho_arquivo):
    entrada = _cache_json_sessao().get(caminho_arquivo)
    if entrada and (time.time() - entrada[0]) < _CACHE_JSON_TTL_SEG:
        return True, copy.deepcopy(entrada[1])
    return False, None

def _limpar_caches_github():
    _ler_json_github_cacheado.clear()
    _baixar_imagem_github_se_faltar.clear()
    _caminhos_repo_github.clear()
    carregar_coordenadas_clientes_xlsx.clear()
    st.session_state.pop("_cache_json_sessao", None)
    st.session_state.pop("_indice_imagens_locais", None)
    st.session_state.pop("_cache_normalizacao_displays", None)

def carregar_json_persistente(caminho_arquivo, padrao, forcar_github=False):
    if not forcar_github:
        achou, dados_cache = _cache_json_obter(caminho_arquivo)
        if achou:
            return dados_cache

    if github_ativo():
        _, repo, branch = _github_config()
        if forcar_github:
            # Busca fresco só deste arquivo, sem limpar o cache dos outros.
            conteudo_bytes, status = _ler_bytes_github_direto(caminho_arquivo)
            if status == "ok" and conteudo_bytes is not None:
                try:
                    dados_gh = json.loads(conteudo_bytes.decode("utf-8"))
                    _escrever_bytes_atomico(caminho_arquivo, conteudo_bytes)
                    _cache_json_guardar(caminho_arquivo, dados_gh)
                    return dados_gh
                except Exception:
                    pass
        else:
            dados_gh, status = _ler_json_github_cacheado(caminho_arquivo, repo, branch)
            if status == "ok" and dados_gh is not None:
                _cache_json_guardar(caminho_arquivo, dados_gh)
                return copy.deepcopy(dados_gh)

    caminho_disco = _caminho_local(caminho_arquivo)
    if os.path.exists(caminho_disco):
        try:
            with open(caminho_disco, "r", encoding="utf-8") as f:
                dados_disco = json.load(f)
            _cache_json_guardar(caminho_arquivo, dados_disco)
            return dados_disco
        except Exception:
            return padrao

    return padrao

def salvar_json_persistente(caminho_arquivo, dados, mensagem_commit):
    texto_json = json.dumps(dados, ensure_ascii=False, indent=2)
    conteudo_bytes = texto_json.encode("utf-8")
    _escrever_bytes_atomico(caminho_arquivo, conteudo_bytes)
    # Atualiza o cache com o dado recém-gravado em vez de limpar tudo e reler.
    _cache_json_guardar(caminho_arquivo, dados)

    if github_ativo():
        ok, detalhe = _enviar_bytes_github(caminho_arquivo, conteudo_bytes, mensagem_commit)
        if not ok:
            alerta_erro(f"❌ ATENÇÃO: Salvo localmente, mas falhou ao gravar no GitHub ({detalhe}).")
            return False
        return True
    return True

def salvar_jsons_persistentes_paralelo(itens):
    # Grava vários JSONs (arquivos diferentes) com os uploads ao GitHub em
    # paralelo. Escrita local e alertas ficam na thread principal, na mesma
    # ordem de antes; as threads só fazem rede, sem tocar na tela do Streamlit.
    preparados = []
    for caminho_arquivo, dados, mensagem_commit in itens:
        conteudo_bytes = json.dumps(dados, ensure_ascii=False, indent=2).encode("utf-8")
        _escrever_bytes_atomico(caminho_arquivo, conteudo_bytes)
        _cache_json_guardar(caminho_arquivo, dados)
        preparados.append((caminho_arquivo, conteudo_bytes, mensagem_commit))

    if not github_ativo():
        return [True] * len(preparados)

    config = _github_config()
    def _enviar(item):
        caminho_arquivo, conteudo_bytes, mensagem_commit = item
        return _enviar_bytes_github(
            caminho_arquivo, conteudo_bytes, mensagem_commit,
            _config=config, _session=requests.Session(),
        )

    with ThreadPoolExecutor(max_workers=len(preparados)) as executor:
        resultados = list(executor.map(_enviar, preparados))

    oks = []
    for (ok, detalhe) in resultados:
        if not ok:
            alerta_erro(f"❌ ATENÇÃO: Salvo localmente, mas falhou ao gravar no GitHub ({detalhe}).")
        oks.append(ok)
    return oks


# --- JSON DEDICADO DE COORDENADAS DE CLIENTES ---
def carregar_coordenadas_json(forcar_github=False):
    dados = carregar_json_persistente(ARQUIVO_JSON_COORDENADAS, None, forcar_github=forcar_github)
    if dados is None:
        return {}
    return dados if isinstance(dados, dict) else {}

def salvar_coordenada_cliente_json(codigo_cliente, latitude, longitude, nome_cliente=""):
    coords_json = carregar_coordenadas_json(forcar_github=True)
    cod_str = str(int(codigo_cliente))
    coords_json[cod_str] = {
        "codigo": int(codigo_cliente),
        "nome": str(nome_cliente or "").strip(),
        "latitude": float(latitude),
        "longitude": float(longitude),
        "atualizado_em": agora_br().strftime("%d/%m/%Y %H:%M")
    }
    return salvar_json_persistente(
        ARQUIVO_JSON_COORDENADAS,
        coords_json,
        f"Atualiza coordenada cliente {cod_str}"
    )


# --- FUNÇÕES DE CARREGAMENTO E PERSISTÊNCIA ---
@st.cache_data
def carregar_planilha():
    caminho_csv = _caminho_local("clientes base atualizado 14112026.csv")
    df = pd.read_csv(caminho_csv, sep=None, engine='python', encoding='utf-8-sig')
    df.columns = df.columns.str.strip() 
    return df

def _slug_arquivo(texto):
    limpo = re.sub(r"[^A-Za-z0-9_-]+", "_", str(texto).strip().lower()).strip("_")
    return limpo or "display"

def _normalizar_nome_comparacao(texto):
    sem_acentos = unicodedata.normalize("NFKD", str(texto or ""))
    sem_acentos = "".join(ch for ch in sem_acentos if not unicodedata.combining(ch))
    return re.sub(r"[^A-Za-z0-9]+", "", sem_acentos).upper()

@st.cache_data(ttl=3600, show_spinner=False)
def _caminhos_repo_github(repo, branch):
    # Lista os arquivos do repositório numa consulta só, para saber se a foto
    # existe no GitHub sem tentar 12 combinações de pasta/extensão por produto.
    token, _, _ = _github_config()
    if not token or not repo:
        return None
    try:
        resp = _get_http_session().get(
            f"https://api.github.com/repos/{repo}/git/trees/{branch}",
            headers=_github_headers(token), params={"recursive": "1"}, timeout=15,
        )
        if resp.status_code != 200:
            return None
        dados_tree = resp.json()
        if dados_tree.get("truncated"):
            return None
        return tuple(
            item.get("path", "") for item in dados_tree.get("tree", [])
            if item.get("type") == "blob"
        )
    except Exception:
        return None

@st.cache_data(ttl=3600, show_spinner=False)
def _baixar_imagem_github_se_faltar(nome_base, repo, branch):
    if not github_ativo() or not nome_base:
        return None
    candidatos = [
        f"{pasta}{nome_base}{ext}"
        for pasta in ["", f"{PASTA_IMAGENS}/"]
        for ext in [".png", ".jpg", ".jpeg", ".PNG", ".JPG", ".JPEG"]
    ]
    caminhos_repo = _caminhos_repo_github(repo, branch)
    if caminhos_repo is not None:
        existentes = set(caminhos_repo)
        candidatos = [c for c in candidatos if c in existentes]
        if not candidatos:
            return None
    for caminho_repo in candidatos:
        caminho_local_img = _caminho_local(caminho_repo)
        if os.path.exists(caminho_local_img):
            return caminho_local_img
        conteudo, status = _ler_bytes_github_direto(caminho_repo)
        if status == "ok" and conteudo:
            _escrever_bytes_atomico(caminho_repo, conteudo)
            return caminho_local_img
    return None

def _indice_imagens_locais():
    # Índice das fotos locais montado uma vez (vale por 60s na sessão), em vez
    # de varrer as pastas com listdir para cada produto a cada rerun.
    guardado = st.session_state.get("_indice_imagens_locais")
    if guardado and (time.time() - guardado[0]) < 60:
        return guardado[1]
    indice = {}
    for pasta in [PASTA_APP, _caminho_local(PASTA_IMAGENS)]:
        if not os.path.isdir(pasta):
            continue
        for arq in os.listdir(pasta):
            caminho = os.path.join(pasta, arq)
            if not os.path.isfile(caminho):
                continue
            nome_sem_ext, ext = os.path.splitext(arq)
            if ext.lower() not in [".png", ".jpg", ".jpeg"]:
                continue
            # Primeira pasta/extensão encontrada vence, como na busca antiga.
            indice.setdefault(nome_sem_ext.upper(), caminho)
            indice.setdefault(_normalizar_nome_comparacao(nome_sem_ext), caminho)
    st.session_state["_indice_imagens_locais"] = (time.time(), indice)
    return indice

def _resolver_imagem_por_codigo_royal(codigo_royal, nome_display=None):
    codigo_limpo = str(codigo_royal or "").strip().upper()
    _, repo, branch = _github_config()
    indice = _indice_imagens_locais()

    if codigo_limpo:
        caminho_local = indice.get(codigo_limpo)
        if caminho_local:
            return caminho_local
        img_gh = _baixar_imagem_github_se_faltar(codigo_limpo, repo, branch)
        if img_gh:
            return img_gh

    nome_norm = _normalizar_nome_comparacao(nome_display)
    if nome_norm:
        caminho_local = indice.get(nome_norm)
        if caminho_local:
            return caminho_local
        img_gh_nome = _baixar_imagem_github_se_faltar(nome_norm, repo, branch)
        if img_gh_nome:
            return img_gh_nome

    return None

def _estrutura_padrao_item(nome, codigo_royal="", saldo_inicial=0, filial_inicial=None, imagem=None, data_vencimento="", grupo="", forcar_amostra=False):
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
        "eh_amostra": _eh_amostra(nome_upper, venc_str, forcar_amostra=forcar_amostra)
    }

def _normalizar_dados_json_sem_cache(dados):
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

def _normalizar_dados_json(dados):
    # Normalizar todos os displays (com busca de foto de cada um) a cada rerun
    # era um dos maiores custos. Cache por conteúdo do JSON bruto, devolvendo
    # cópia profunda para quem chama poder mutar sem contaminar o cache.
    try:
        chave = hashlib.sha256(
            json.dumps(dados, ensure_ascii=False, sort_keys=True, default=str).encode("utf-8")
        ).hexdigest()
    except Exception:
        return _normalizar_dados_json_sem_cache(dados)
    guardado = st.session_state.get("_cache_normalizacao_displays")
    if guardado and guardado[0] == chave and (time.time() - guardado[1]) < 300:
        return copy.deepcopy(guardado[2])
    normalizados = _normalizar_dados_json_sem_cache(dados)
    st.session_state["_cache_normalizacao_displays"] = (chave, time.time(), copy.deepcopy(normalizados))
    return normalizados

def salvar_displays_json(dados, mensagem_commit="Atualiza displays.json via Emissão de Recibos MPDV"):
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

    pasta_img_local = _caminho_local(PASTA_IMAGENS)
    os.makedirs(pasta_img_local, exist_ok=True)
    caminho_rel = os.path.join(PASTA_IMAGENS, f"{base_nome}{ext}")
    caminho = _caminho_local(caminho_rel)
    conteudo_bytes = uploaded_file.getbuffer().tobytes()
    _escrever_bytes_atomico(caminho_rel, conteudo_bytes)
    _baixar_imagem_github_se_faltar.clear()
    _caminhos_repo_github.clear()
    st.session_state.pop("_indice_imagens_locais", None)
    st.session_state.pop("_cache_normalizacao_displays", None)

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

    txt_legado_path = _caminho_local(ARQUIVO_TXT_LEGADO)
    if os.path.exists(txt_legado_path):
        with open(txt_legado_path, "r", encoding="utf-8") as f:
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

    itens_salvar = [(ARQUIVO_JSON_DISPLAYS, dados, f"Entrada NF {nota_limpa} - {filial}")]
    if registros_entrada:
        entradas_atuais_nf = carregar_entradas_json(forcar_github=True)
        entradas_atuais_nf.extend(registros_entrada)
        itens_salvar.append((ARQUIVO_JSON_ENTRADAS, entradas_atuais_nf, f"Registra itens NF {nota_limpa} ({filial})"))
    itens_salvar.append((ARQUIVO_JSON_NOTAS, notas, f"Registra NF {nota_limpa} - {filial}"))
    oks_salvar = salvar_jsons_persistentes_paralelo(itens_salvar)
    ok_disp = oks_salvar[0]
    ok_entradas = oks_salvar[1] if registros_entrada else True
    ok_notas = oks_salvar[-1]

    if ok_disp and ok_entradas and ok_notas:
        return True, f"NF {nota_limpa} salva em {filial} ({len(itens_normalizados)} item(ns), total {total_qtd_nota} un.)!"
    return False, "A nota foi processada localmente, mas houve alerta ao gravar no GitHub."

def estornar_e_excluir_nota_fiscal(indice_na_lista, observacao_estorno=""):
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

    ok_disp, ok_ent, ok_notas = salvar_jsons_persistentes_paralelo([
        (ARQUIVO_JSON_DISPLAYS, dados, f"Estorna estoque da NF {num_nf} ({filial_nf})"),
        (ARQUIVO_JSON_ENTRADAS, entradas, f"Registra estorno NF {num_nf}"),
        (ARQUIVO_JSON_NOTAS, notas, f"Apaga NF {num_nf} ({filial_nf})"),
    ])

    if ok_disp and ok_ent and ok_notas:
        detalhe = (" — " + " | ".join(resumo_estornos)) if resumo_estornos else ""
        return True, f"NF {num_nf} apagada e estornada em {filial_nf}{detalhe}."
    return False, "A nota foi removida localmente, mas houve alerta ao gravar no GitHub."

def upsert_display_json(codigo_royal, nome_display, filial, saldo, caminho_imagem=None, observacao="", data_vencimento=None, grupo="", forcar_amostra=False):
    dados = carregar_e_sincronizar_displays(forcar_github=True)
    nome_upper = nome_display.strip().upper()
    royal_upper = str(codigo_royal or "").strip().upper()
    saldo_int = max(0, int(saldo))
    data_hora_agora = agora_br().strftime("%d/%m/%Y %H:%M")
    dt_v = _parse_data_flexivel(data_vencimento)
    venc_str = _formatar_data_br(dt_v)
    amostra_flag = _eh_amostra(nome_upper, venc_str, forcar_amostra=forcar_amostra)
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
        grupo=grupo_norm,
        forcar_amostra=forcar_amostra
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

    ok_disp, ok_saidas = salvar_jsons_persistentes_paralelo([
        (ARQUIVO_JSON_DISPLAYS, dados, f"Baixa estoque recibo {id_recibo} ({filial_selecionada})"),
        (ARQUIVO_JSON_SAIDAS, saidas, f"Registra saída recibo {id_recibo} - {nome_cliente}"),
    ])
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


# --- PDF CLÁSSICO DE DISTRIBUIÇÃO DE ESTOQUE POR FILIAL ---
def _texto_latin1_seguro(texto):
    limpo = unicodedata.normalize("NFKD", str(texto or ""))
    sem_acento = "".join(ch for ch in limpo if not unicodedata.combining(ch))
    return sem_acento.encode("latin-1", "replace").decode("latin-1")

class EstoqueClassicoPDF(FPDF):
    def __init__(self, subtitulo_filtro, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.subtitulo_filtro = subtitulo_filtro

    def header(self):
        self.set_font("Times", "B", 14)
        self.set_text_color(30, 30, 30)
        self.cell(0, 7, _texto_latin1_seguro("RELATORIO DE ESTOQUE POR FILIAL"), ln=1, align="C")

        self.set_font("Times", "I", 9.5)
        self.set_text_color(85, 85, 85)
        self.cell(0, 5, _texto_latin1_seguro(self.subtitulo_filtro), ln=1, align="C")
        self.ln(2)
        self.set_draw_color(120, 120, 120)
        self.line(self.l_margin, self.get_y(), self.w - self.r_margin, self.get_y())
        self.ln(4)

    def footer(self):
        self.set_y(-12)
        self.set_font("Times", "I", 8)
        self.set_text_color(110, 110, 110)
        self.cell(
            0,
            6,
            _texto_latin1_seguro(f"Emissao de Recibos MPDV  |  Pagina {self.page_no()}/{{nb}}"),
            align="C"
        )

def gerar_pdf_estoque_classico(dados_displays_fonte, filial_pdf, grupo_filtro, ocultar_zerados_filtro, modo_grade):
    filiais_sel = TODAS_FILIAIS if filial_pdf == "Todas" else [filial_pdf]
    subtitulo = (
        f"Emitido em: {agora_br().strftime('%d/%m/%Y %H:%M')}  |  "
        f"Filial: {filial_pdf}  |  Grupo: {grupo_filtro}  |  "
        f"Zerados: {'Ocultos' if ocultar_zerados_filtro else 'Exibidos'}"
    )

    pdf = EstoqueClassicoPDF(subtitulo_filtro=subtitulo, orientation="L" if (modo_grade == "Grade Cruzada (Item x Filiais)" and len(filiais_sel) > 2) else "P", unit="mm", format="A4")
    pdf.alias_nb_pages()
    pdf.set_auto_page_break(auto=True, margin=16)
    pdf.add_page()

    largura_util = pdf.w - pdf.l_margin - pdf.r_margin
    total_geral_un = 0
    linhas_pdf = []

    if modo_grade == "Grade Cruzada (Item x Filiais)":
        for item in dados_displays_fonte:
            grupo_i = _normalizar_grupo(item.get("grupo", ""), nome_item=item.get("nome", ""), cod_mestre=item.get("codigo_royal", ""))
            if grupo_filtro != "Todos" and grupo_i != grupo_filtro:
                continue
            saldos = item.get("saldos_por_filial", {})
            vals_fl = {fl: int(saldos.get(fl, 0)) for fl in filiais_sel}
            soma_fl = sum(vals_fl.values())
            if ocultar_zerados_filtro and soma_fl == 0:
                continue
            total_geral_un += soma_fl
            linhas_pdf.append({
                "grupo": grupo_i,
                "item": item.get("nome", ""),
                "venc": item.get("data_vencimento") or "-",
                "vals": vals_fl,
                "total": soma_fl
            })

        w_grupo = 22
        w_total = 18
        w_venc = 22
        w_fl = max(24, min(36, int((largura_util - w_grupo - w_total - w_venc) * 0.42 / max(1, len(filiais_sel)))))
        w_item = max(45, largura_util - w_grupo - w_venc - w_total - (w_fl * len(filiais_sel)))

        pdf.set_font("Times", "B", 8.5)
        pdf.set_fill_color(235, 235, 235)
        pdf.set_text_color(20, 20, 20)
        pdf.set_draw_color(150, 150, 150)

        pdf.cell(w_grupo, 7, "Grupo", border=1, fill=True, align="C")
        pdf.cell(w_item, 7, "Material / Display / Amostra", border=1, fill=True)
        pdf.cell(w_venc, 7, "Venc.", border=1, fill=True, align="C")
        for fl in filiais_sel:
            abrev_fl = fl if len(fl) <= 14 else fl[:12] + "."
            pdf.cell(w_fl, 7, _texto_latin1_seguro(abrev_fl), border=1, fill=True, align="C")
        pdf.cell(w_total, 7, "Total", border=1, fill=True, align="C")
        pdf.ln()

        pdf.set_font("Times", "", 8)
        for idx_l, ln_p in enumerate(linhas_pdf):
            if idx_l % 2 == 1:
                pdf.set_fill_color(250, 250, 250)
                fill_row = True
            else:
                fill_row = False

            nome_curto = _texto_latin1_seguro(ln_p["item"])
            max_chars = max(18, int(w_item / 1.9))
            if len(nome_curto) > max_chars:
                nome_curto = nome_curto[:max_chars - 3] + "..."

            pdf.cell(w_grupo, 6.5, _texto_latin1_seguro(ln_p["grupo"])[:10], border=1, fill=fill_row, align="C")
            pdf.cell(w_item, 6.5, nome_curto, border=1, fill=fill_row)
            pdf.cell(w_venc, 6.5, _texto_latin1_seguro(ln_p["venc"]), border=1, fill=fill_row, align="C")
            for fl in filiais_sel:
                pdf.cell(w_fl, 6.5, str(ln_p["vals"].get(fl, 0)), border=1, fill=fill_row, align="C")
            pdf.set_font("Times", "B", 8)
            pdf.cell(w_total, 6.5, str(ln_p["total"]), border=1, fill=fill_row, align="C")
            pdf.set_font("Times", "", 8)
            pdf.ln()
    else:
        for item in dados_displays_fonte:
            grupo_i = _normalizar_grupo(item.get("grupo", ""), nome_item=item.get("nome", ""), cod_mestre=item.get("codigo_royal", ""))
            if grupo_filtro != "Todos" and grupo_i != grupo_filtro:
                continue
            saldos = item.get("saldos_por_filial", {})
            venc_i = item.get("data_vencimento") or "-"
            for fl in filiais_sel:
                s_val = int(saldos.get(fl, 0))
                if ocultar_zerados_filtro and s_val == 0:
                    continue
                total_geral_un += s_val
                linhas_pdf.append({
                    "filial": fl,
                    "grupo": grupo_i,
                    "item": item.get("nome", ""),
                    "venc": venc_i,
                    "saldo": s_val
                })

        w_fl = 38
        w_grp = 20
        w_venc = 22
        w_qtd = 18
        w_item = max(45, largura_util - w_fl - w_grp - w_venc - w_qtd)

        pdf.set_font("Times", "B", 8.5)
        pdf.set_fill_color(235, 235, 235)
        pdf.set_text_color(20, 20, 20)
        pdf.set_draw_color(150, 150, 150)

        pdf.cell(w_fl, 7, "Filial", border=1, fill=True)
        pdf.cell(w_grp, 7, "Grupo", border=1, fill=True, align="C")
        pdf.cell(w_item, 7, "Material / Display / Amostra", border=1, fill=True)
        pdf.cell(w_venc, 7, "Venc.", border=1, fill=True, align="C")
        pdf.cell(w_qtd, 7, "Saldo", border=1, fill=True, align="C")
        pdf.ln()

        pdf.set_font("Times", "", 8)
        for idx_l, ln_p in enumerate(linhas_pdf):
            fill_row = (idx_l % 2 == 1)
            if fill_row:
                pdf.set_fill_color(250, 250, 250)

            nome_curto = _texto_latin1_seguro(ln_p["item"])
            max_chars = max(18, int(w_item / 1.9))
            if len(nome_curto) > max_chars:
                nome_curto = nome_curto[:max_chars - 3] + "..."

            pdf.cell(w_fl, 6.5, _texto_latin1_seguro(ln_p["filial"])[:18], border=1, fill=fill_row)
            pdf.cell(w_grp, 6.5, _texto_latin1_seguro(ln_p["grupo"])[:9], border=1, fill=fill_row, align="C")
            pdf.cell(w_item, 6.5, nome_curto, border=1, fill=fill_row)
            pdf.cell(w_venc, 6.5, _texto_latin1_seguro(ln_p["venc"]), border=1, fill=fill_row, align="C")
            pdf.set_font("Times", "B", 8)
            pdf.cell(w_qtd, 6.5, str(ln_p["saldo"]), border=1, fill=fill_row, align="C")
            pdf.set_font("Times", "", 8)
            pdf.ln()

    if not linhas_pdf:
        pdf.ln(6)
        pdf.set_font("Times", "I", 10)
        pdf.cell(0, 8, _texto_latin1_seguro("Nenhum item encontrado para os filtros selecionados."), ln=1, align="C")
    else:
        pdf.ln(3)
        pdf.set_font("Times", "B", 9.5)
        pdf.set_fill_color(242, 242, 242)
        pdf.cell(largura_util, 7.5, _texto_latin1_seguro(f"Total Geral do Relatorio: {total_geral_un} unidade(s)  |  Linhas: {len(linhas_pdf)}"), border=1, ln=1, align="R", fill=True)

    saida_pdf = pdf.output(dest="S")
    if isinstance(saida_pdf, bytes):
        return saida_pdf
    if isinstance(saida_pdf, bytearray):
        return bytes(saida_pdf)
    return saida_pdf.encode("latin-1", "replace")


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
        for ext_l in ["logo.png", "logo.jpg", "logo.jpeg"]:
            if os.path.exists(_caminho_local(ext_l)):
                caminho_logo = _caminho_local(ext_l)
                break
        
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


# --- 3. INTERFACE PRINCIPAL ---
st.title("Emissão de Recibos MPDV")

if not github_ativo():
    alerta_aviso(
        "⚠️ Backup automático no GitHub DESATIVADO (GITHUB_TOKEN / GITHUB_REPO não configurados nos Secrets). "
        "Os dados estão sendo salvos apenas localmente e podem sumir se o app reiniciar."
    )

MENU_OPCOES = [
    "1. Emissão de Recibo",
    "2. Entrada de Nota Fiscal (NF)",
    "3. Estoque, Amostras e Cadastros",
    "4. Históricos e Relatórios",
    "5. Mapa (Estoque e Envios)"
]

menu_ativo = st.radio(
    "Menu Principal:",
    MENU_OPCOES,
    horizontal=True,
    key="menu_principal_mpdv"
)
st.divider()

dados_displays = carregar_e_sincronizar_displays()
lista_displays = [item["nome"] for item in dados_displays]
# Só carrega cada JSON no menu que usa (o rodapé de status carrega o restante
# quando chega nele, com o cache de sessão deixando isso leve nos reruns).
presets_email = carregar_presets_json() if menu_ativo in ("1. Emissão de Recibo", "3. Estoque, Amostras e Cadastros") else None
saidas_atuais = carregar_saidas_json() if menu_ativo in ("4. Históricos e Relatórios", "5. Mapa (Estoque e Envios)") else None
entradas_atuais = carregar_entradas_json() if menu_ativo == "4. Históricos e Relatórios" else None
notas_atuais = carregar_notas_json() if menu_ativo in ("2. Entrada de Nota Fiscal (NF)", "4. Históricos e Relatórios") else None
coords_json_atuais = carregar_coordenadas_json() if menu_ativo == "5. Mapa (Estoque e Envios)" else None

grupos_cadastrados = sorted({
    _normalizar_grupo(it.get("grupo", ""), nome_item=it.get("nome", ""), cod_mestre=it.get("codigo_royal", ""))
    for it in dados_displays
} | {"Royal", "Mars", "Geral"})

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

if "msg_estoque_atualizado" in st.session_state:
    alerta_sucesso(st.session_state.pop("msg_estoque_atualizado"))


# ==============================================================================
# ÁREA 1: EMISSÃO DE RECIBO
# ==============================================================================
if menu_ativo == "1. Emissão de Recibo":
    if not os.path.exists(_caminho_local("logo.png")) and not os.path.exists(_caminho_local("logo.jpg")):
        alerta_aviso("⚠️ O logotipo não foi encontrado no sistema. Suba um arquivo com o nome 'logo.png' ou 'logo.jpg' no GitHub para que ele apareça no PDF.")

    try:
        df_clientes = carregar_planilha()
    except FileNotFoundError:
        alerta_erro("❌ O arquivo de clientes não foi encontrado.")
        renderizar_rodape()
        st.stop()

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
                    
                    nome_arquivo = _caminho_local(f"Recibo_{codigo_int}.pdf")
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


# ==============================================================================
# ÁREA 2: ENTRADA DE NOTA FISCAL (NF)
# ==============================================================================
elif menu_ativo == "2. Entrada de Nota Fiscal (NF)":
    if "itens_nf_rascunho" not in st.session_state:
        st.session_state["itens_nf_rascunho"] = []

    aba_nf_lancar, aba_nf_lista, aba_nf_apagar = st.tabs(["➕ Lançar / Importar NF", "📋 Notas Lançadas", "🗑️ Apagar / Estornar NF"])

    with aba_nf_lancar:
        st.markdown("#### 📄 Importar XML da NF-e")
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
                st.rerun()

        st.markdown("##### ⬇️ Baixar o XML direto da SEFAZ pela chave (certificado A1)")
        st.caption(
            "Cole a chave acima, envie o certificado A1 (.pfx) da empresa e digite a senha dele. "
            "O programa baixa o XML da SEFAZ e já preenche nota, data, fornecedor e itens. "
            "A senha e o certificado são usados só nesta consulta e não ficam salvos."
        )
        col_cert1, col_cert2 = st.columns([2, 1])
        with col_cert1:
            cert_a1_upload = st.file_uploader(
                "Certificado A1 da empresa (.pfx ou .p12):",
                type=["pfx", "p12"],
                key="nf_cert_a1_upload",
            )
        with col_cert2:
            senha_cert_input = st.text_input(
                "Senha do certificado:",
                type="password",
                key="nf_cert_senha_input",
            )
        baixar_xml_clicado = st.button(
            "⬇️ Baixar e ler XML pela chave",
            use_container_width=True,
            key="btn_baixar_xml_chave_nf",
        )

        if baixar_xml_clicado:
            chave_validada, erro_chave = _validar_chave_nfe_dv(chave_nfe_input)
            if erro_chave:
                st.warning(erro_chave)
            elif cert_a1_upload is None:
                st.warning("Envie o arquivo do certificado A1 (.pfx) da empresa para baixar o XML.")
            elif not senha_cert_input:
                st.warning("Digite a senha do certificado (ela é usada só agora e não fica salva).")
            else:
                with st.spinner("Consultando a SEFAZ e baixando o XML da nota..."):
                    xml_baixado, erro_download = _baixar_xml_nfe_pela_chave(
                        chave_validada,
                        cert_a1_upload.getvalue(),
                        senha_cert_input,
                    )
                if erro_download:
                    st.warning(erro_download)
                else:
                    dados_xml, msg_xml = _interpretar_xml_nfe(xml_baixado)
                    if not dados_xml:
                        st.warning(msg_xml)
                    else:
                        if dados_xml["numero_nota"]:
                            st.session_state["nf_numero_input"] = dados_xml["numero_nota"]
                        if dados_xml["data_emissao"]:
                            st.session_state["nf_data_input"] = dados_xml["data_emissao"]
                        if dados_xml["fornecedor"]:
                            st.session_state["nf_forn_input"] = dados_xml["fornecedor"]
                        # Nao mexer em nf_chave_input aqui: esse campo ja foi criado
                        # nesta execucao e o Streamlit proibe alterar o valor dele
                        # depois (StreamlitWidgetAlreadyInstantiatedError). A chave
                        # ja esta no campo, foi ela que baixou o XML.
                        if dados_xml["itens"]:
                            st.session_state["itens_nf_rascunho"] = dados_xml["itens"]
                        st.session_state["msg_estoque_atualizado"] = (
                            f"⬇️ XML baixado da SEFAZ! NF {dados_xml['numero_nota'] or '-'} com "
                            f"{len(dados_xml['itens'])} item(ns) carregado(s) na grade. "
                            "Confira a filial e os itens antes de finalizar."
                        )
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

        parecidos_item_atual = buscar_nomes_parecidos(mat_lote_input, lista_displays) if mat_lote_input.strip() else []
        nome_final_add = mat_lote_input.strip().upper()
        if parecidos_item_atual:
            alerta_aviso(
                f"⚠️ Encontrei nome(s) parecido(s) já cadastrado(s): <b>{', '.join(parecidos_item_atual)}</b>."
            )
            unificar_add = st.checkbox(
                "Unificar neste item já cadastrado para evitar duplicidade",
                value=True,
                key="nf_unificar_parecido_add"
            )
            if unificar_add:
                nome_final_add = st.selectbox(
                    "Escolha qual item existente unificar:",
                    parecidos_item_atual,
                    key="nf_escolha_parecido_add"
                )

        col_grp1, col_grp2 = st.columns([1.5, 1.5])
        with col_grp1:
            grupo_nf_sel = st.selectbox("Grupo / Fabricante:", ["Royal", "Mars", "Outro"], key="nf_grupo_sel")
        with col_grp2:
            if grupo_nf_sel == "Outro":
                grupo_nf_custom = st.text_input("Digite o Grupo / Fabricante:", placeholder="Ex: PREMIER / NESTLÉ", key="nf_grupo_custom")
            else:
                grupo_nf_custom = ""

        grupo_nf_definido = _normalizar_grupo(
            grupo_nf_custom if grupo_nf_sel == "Outro" else grupo_nf_sel,
            nome_item=nome_final_add,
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

        if _eh_amostra(nome_final_add, venc_nf_input):
            _, st_v_nf = _status_vencimento(venc_nf_input)
            st.caption(f"🧪 Identificado como **AMOSTRA** ({st_v_nf}) | Grupo: **{grupo_nf_definido}**.")
        else:
            st.caption(f"🏷️ Grupo que será gravado no item: **{grupo_nf_definido}**.")

        col_btn_nf1, col_btn_nf2 = st.columns([1.5, 1])
        with col_btn_nf1:
            if st.button("➕ ADD Item na Nota", use_container_width=True, key="btn_add_item_nf"):
                if not nome_final_add:
                    st.warning("Informe o Material/Lote antes de adicionar.")
                else:
                    st.session_state["itens_nf_rascunho"].append({
                        "material_lote": nome_final_add,
                        "cod_mestre": cod_mestre_input.strip().upper(),
                        "forn": forn_input.strip().upper(),
                        "grupo": grupo_nf_definido,
                        "qtd": int(qtd_nf_input),
                        "data_vencimento": _formatar_data_br(venc_nf_input)
                    })
                    st.rerun()
        with col_btn_nf2:
            if st.button("🧹 Limpar Itens", use_container_width=True, key="btn_limpar_itens_nf"):
                st.session_state["itens_nf_rascunho"] = []
                st.rerun()

        rascunho = st.session_state["itens_nf_rascunho"]
        if rascunho:
            alertas_grade = []
            for r_item in rascunho:
                sug_g = buscar_nomes_parecidos(r_item["material_lote"], lista_displays)
                if sug_g:
                    alertas_grade.append(f"**{r_item['material_lote']}** ↔ *{', '.join(sug_g)}*")
            if alertas_grade:
                alerta_aviso(
                    "🔎 Possível nome parecido encontrado entre os itens da nota e o estoque atual:<br>"
                    + "<br>".join(alertas_grade)
                )
                if st.button("🔗 Unificar Automaticamente Itens Parecidos na Grade", use_container_width=True, key="btn_unificar_grade_nf"):
                    for r_item in rascunho:
                        sug_g = buscar_nomes_parecidos(r_item["material_lote"], lista_displays)
                        if sug_g:
                            r_item["material_lote"] = sug_g[0]
                    st.session_state["msg_estoque_atualizado"] = "🔗 Itens parecidos da grade unificados com os cadastros existentes!"
                    st.rerun()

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
                st.rerun()

    with aba_nf_lista:
        st.markdown("#### 📋 Todas as notas que deram entrada")
        if not notas_atuais:
            st.info("Nenhuma nota fiscal lançada ainda.")
        else:
            st.caption(f"{len(notas_atuais)} nota(s) lançada(s), da mais recente para a mais antiga.")
            for nota_reg in reversed(notas_atuais):
                titulo_nota = (
                    f"NF {nota_reg.get('nota', '-')} | Data: {nota_reg.get('data', '-')} | "
                    f"Filial: {nota_reg.get('filial', '-')} | Total: {nota_reg.get('total_qtd', 0)} un."
                )
                with st.expander(titulo_nota):
                    itens_nota_reg = nota_reg.get("itens", []) or []
                    if not itens_nota_reg:
                        st.caption("Sem itens registrados nesta nota.")
                    else:
                        df_itens_nota = pd.DataFrame([{
                            "Material/Lote": it.get("material_lote", ""),
                            "Cód. Mestre": it.get("cod_mestre", ""),
                            "Fornecedor": it.get("forn", ""),
                            "Qtd": it.get("qtd", 0),
                            "Vencimento": it.get("data_vencimento", ""),
                        } for it in itens_nota_reg])
                        st.dataframe(df_itens_nota, use_container_width=True, hide_index=True)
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
            st.caption(f"Itens que serão estornados **apenas** de **{nota_sel_preview.get('filial', '-')}**: {itens_prev_str or '-'}")

            obs_nf_exp_apagar = st.text_input(
                "Motivo para apagar a nota (Opcional):",
                placeholder="Ex: Nota ainda não chegou na filial / lançamento duplicado",
                key="obs_apagar_nf_exp"
            )
            conf_nf_exp_apagar = st.checkbox(
                "Confirmo que desejo apagar esta nota e estornar os saldos apenas nessa filial",
                key="conf_apagar_nf_exp"
            )
            if st.button("🗑️ Apagar Nota e Estornar Tudo dos JSONs", use_container_width=True, key="btn_apagar_nf_exp"):
                if not conf_nf_exp_apagar:
                    st.warning("Marque a caixa de confirmação antes de apagar a nota.")
                else:
                    ok_ap_e, msg_ap_e = estornar_e_excluir_nota_fiscal(int(idx_nf_exp), observacao_estorno=obs_nf_exp_apagar)
                    st.session_state["msg_estoque_atualizado"] = ("✅ " if ok_ap_e else "⚠️ ") + msg_ap_e
                    st.rerun()


# ==============================================================================
# ÁREA 3: ESTOQUE, AMOSTRAS E CADASTROS
# ==============================================================================
elif menu_ativo == "3. Estoque, Amostras e Cadastros":
    col_vf1, col_vf2 = st.columns([2, 2])
    with col_vf1:
        filial_visao = st.selectbox("Filial:", ["Todas"] + TODAS_FILIAIS, key="visao_filial_sel")
    with col_vf2:
        grupo_visao = st.selectbox("Grupo / Fabricante:", ["Todos"] + grupos_cadastrados, key="visao_grupo_sel")

    ocultar_zerados = st.checkbox("Ocultar itens com Saldo Atual = 0", value=True, key="ocultar_zerados_est")

    st.markdown("### 🏢 Resumo Visual por Filial")
    cols_res_fl = st.columns(len(TODAS_FILIAIS))
    for idx_fl, fl_card in enumerate(TODAS_FILIAIS):
        total_fl_card = sum(
            int(it.get("saldos_por_filial", {}).get(fl_card, 0))
            for it in dados_displays
            if grupo_visao == "Todos" or _normalizar_grupo(it.get("grupo", ""), nome_item=it.get("nome", ""), cod_mestre=it.get("codigo_royal", "")) == grupo_visao
        )
        itens_ativos_fl = sum(
            1 for it in dados_displays
            if int(it.get("saldos_por_filial", {}).get(fl_card, 0)) > 0
            and (grupo_visao == "Todos" or _normalizar_grupo(it.get("grupo", ""), nome_item=it.get("nome", ""), cod_mestre=it.get("codigo_royal", "")) == grupo_visao)
        )
        with cols_res_fl[idx_fl]:
            st.markdown(
                f'<div class="card-filial-mpdv">'
                f'<div style="font-size:12px;font-weight:bold;">{fl_card}</div>'
                f'<div style="font-size:20px;font-weight:bold;">{total_fl_card} un.</div>'
                f'<div style="font-size:11px;">{itens_ativos_fl} item(ns) com saldo</div>'
                f'</div>',
                unsafe_allow_html=True
            )

    st.markdown("### ⏳ Amostras e Dias para Vencimento")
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
    st.markdown("### 📦 Distribuição Visual do Estoque por Filial")
    modo_grade_est = st.radio(
        "Visualização do estoque:",
        ["Grade Cruzada (Item x Filiais)", "Lista Detalhada por Filial"],
        horizontal=True,
        key="modo_grade_est_radio"
    )

    if modo_grade_est == "Grade Cruzada (Item x Filiais)":
        linhas_cruzadas = []
        for item in dados_displays:
            grupo_i = _normalizar_grupo(item.get("grupo", ""), nome_item=item.get("nome", ""), cod_mestre=item.get("codigo_royal", ""))
            if grupo_visao != "Todos" and grupo_i != grupo_visao:
                continue
            saldos = item.get("saldos_por_filial", {})
            vals_fl = {fl: int(saldos.get(fl, 0)) for fl in TODAS_FILIAIS}
            if filial_visao != "Todas":
                if ocultar_zerados and vals_fl.get(filial_visao, 0) == 0:
                    continue
            else:
                if ocultar_zerados and sum(vals_fl.values()) == 0:
                    continue
            venc_i = item.get("data_vencimento", "")
            _, status_v = _status_vencimento(venc_i)
            linha = {
                "Grupo": grupo_i,
                "Cód. Royal": item.get("codigo_royal", ""),
                "Display / Amostra": item.get("nome", ""),
                "Vencimento": venc_i or "-",
                "Prazo": status_v,
            }
            for fl in TODAS_FILIAIS:
                linha[fl] = vals_fl[fl]
            linha["Total"] = sum(vals_fl.values())
            linhas_cruzadas.append(linha)

        df_cruz = pd.DataFrame(linhas_cruzadas)
        if df_cruz.empty:
            st.info("Nenhum item encontrado para o filtro atual.")
        else:
            st.dataframe(df_cruz, use_container_width=True, hide_index=True)
            _renderizar_botoes_exportacao(df_cruz, f"estoque_grade_{_slug_arquivo(filial_visao)}", "exp_est_grade")
    else:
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
        st.caption(f"Filial: **{filial_visao}**  |  Grupo: **{grupo_visao}**  |  Linhas: **{len(df_est_visao)}**  |  Total: **{total_estoque_visao}**")
        if df_est_visao.empty:
            st.info("Nenhum item encontrado para o filtro atual.")
        else:
            st.dataframe(df_est_visao, use_container_width=True, hide_index=True)
            _renderizar_botoes_exportacao(df_est_visao, f"estoque_atual_{_slug_arquivo(filial_visao)}", "exp_est_visao")

    with st.expander("🖨️ Baixar PDF Clássico (Pode Retirar por Filial)"):
        col_pdf_f1, col_pdf_f2 = st.columns([2, 1])
        with col_pdf_f1:
            idx_fl_pdf_padrao = (["Todas"] + TODAS_FILIAIS).index(filial_visao) if filial_visao in (["Todas"] + TODAS_FILIAIS) else 0
            filial_pdf_sel = st.selectbox(
                "Filial do PDF (escolha uma filial ou Todas):",
                ["Todas"] + TODAS_FILIAIS,
                index=idx_fl_pdf_padrao,
                key="pdf_estoque_filial_sel"
            )
        with col_pdf_f2:
            st.markdown("<br>", unsafe_allow_html=True)
            preparar_pdf_est_btn = st.button("📄 Gerar PDF Clássico", use_container_width=True, key="btn_gerar_pdf_est_classico")

        if preparar_pdf_est_btn:
            st.session_state["pdf_estoque_classico_bytes"] = gerar_pdf_estoque_classico(
                dados_displays_fonte=dados_displays,
                filial_pdf=filial_pdf_sel,
                grupo_filtro=grupo_visao,
                ocultar_zerados_filtro=ocultar_zerados,
                modo_grade=modo_grade_est
            )
            st.session_state["pdf_estoque_classico_nome"] = f"Estoque_{_slug_arquivo(filial_pdf_sel)}_{agora_br().strftime('%Y%m%d_%H%M')}.pdf"

        if "pdf_estoque_classico_bytes" in st.session_state:
            st.download_button(
                label="📥 Baixar PDF Pronto",
                data=st.session_state["pdf_estoque_classico_bytes"],
                file_name=st.session_state.get("pdf_estoque_classico_nome", "Estoque_Filial.pdf"),
                mime="application/pdf",
                use_container_width=True,
                key="dl_pdf_estoque_classico"
            )

    st.divider()
    st.markdown("### 🛠️ Gerenciar Itens, Saldos, Fotos e Presets")
    aba_cad, aba_inc_lote, aba_est, aba_del_disp, aba_preset = st.tabs([
        "➕ Novo / Salvar",
        "📥 Saldo por Filial",
        "🔄 Estoque e Foto",
        "🗑️ Excluir / Zerados",
        "✉️ Presets E-mail"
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

        c3, c4 = st.columns([2, 1])
        with c3:
            filial_cadastro = st.selectbox("Filial:", TODAS_FILIAIS, key="filial_display_json")
        with c4:
            saldo_cadastro = st.number_input("Saldo:", min_value=0, step=1, value=0, key="saldo_display_json")

        nome_parece_amostra = str(novo_display_input or "").strip().upper().startswith(("AM", "AMOSTRA"))
        marcar_como_amostra = st.checkbox(
            "É amostra? (exige data de vencimento obrigatória)",
            value=nome_parece_amostra,
            key="chk_eh_amostra_cad"
        )
        exigir_venc = nome_parece_amostra or marcar_como_amostra

        if exigir_venc:
            venc_cad = st.date_input(
                "Data de Vencimento (OBRIGATÓRIA para amostra):",
                value=None,
                format="DD/MM/YYYY",
                key="venc_cad_obrigatoria"
            )
            if venc_cad:
                _, st_v_cad = _status_vencimento(venc_cad)
                st.caption(f"🧪 Amostra com vencimento em **{_formatar_data_br(venc_cad)}** ({st_v_cad}) | Grupo: **{grupo_cad_final}**.")
            else:
                alerta_aviso("⚠️ Amostras exigem Data de Vencimento para serem cadastradas.")
        else:
            tem_venc_cad = st.checkbox("Informar data de vencimento?", key="tem_venc_cad_json")
            venc_cad = st.date_input("Data Vencimento:", value=agora_br().date(), format="DD/MM/YYYY", key="venc_cad_json") if tem_venc_cad else None
            st.caption(f"🏷️ Grupo: **{grupo_cad_final}**.")

        obs_cad = st.text_input("Observação (Opcional):", placeholder="Ex: Recebimento inicial / Acerto manual", key="obs_cad_json")
        foto_cad = st.file_uploader("Upload de foto:", type=["png", "jpg", "jpeg"], key="foto_cad_json")

        if st.button("💾 Salvar no displays.json", use_container_width=True):
            if not novo_display_input.strip():
                st.warning("Digite o nome do material/display.")
            elif exigir_venc and not venc_cad:
                alerta_erro("❌ Não é permitido cadastrar amostra sem Data de Vencimento. Preencha a data para continuar.")
            else:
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
                    grupo=grupo_cad_final,
                    forcar_amostra=exigir_venc
                )
                sufixo_gh = " e sincronizado no GitHub!" if ok_gh and github_ativo() else "!"
                st.session_state["msg_estoque_atualizado"] = f"✅ Display {'cadastrado' if status == 'criado' else 'atualizado'} em {filial_cadastro} com saldo {int(saldo_cadastro)}{sufixo_gh}"
                st.rerun()

    with aba_inc_lote:
        if not lista_displays:
            st.info("Nenhum display cadastrado ainda.")
        else:
            disp_lote = st.selectbox("Escolha o display para incluir/ajustar saldo por filial:", lista_displays, key="disp_lote_sel")
            modo_lote = st.radio(
                "Operação para as filiais preenchidas:",
                ["Somar saldo (+)", "Definir saldo exato (=)"],
                horizontal=True,
                key="modo_lote_radio"
            )
            st.caption("Preencha apenas a filial desejada (ou todas) e deixe as demais em branco para não alterar.")

            item_lote = obter_item_display(dados_displays, disp_lote) or {}
            saldos_atuais_lote = item_lote.get("saldos_por_filial", {})
            venc_lote = item_lote.get("data_vencimento", "")
            grupo_lote = _normalizar_grupo(item_lote.get("grupo", ""), nome_item=disp_lote, cod_mestre=item_lote.get("codigo_royal", ""))
            st.caption(f"🏷️ Grupo: **{grupo_lote}**")
            if _eh_amostra(disp_lote, venc_lote, bool(item_lote.get("eh_amostra", False))):
                _, st_v_lote = _status_vencimento(venc_lote)
                st.caption(f"🧪 Amostra — Vencimento: `{venc_lote or '-'}` ({st_v_lote})")

            entradas_filiais = {}
            for fl in TODAS_FILIAIS:
                atual_fl = int(saldos_atuais_lote.get(fl, 0))
                txt_val = st.text_input(
                    f"{fl} (Saldo atual: {atual_fl})",
                    placeholder="Em branco = não alterar",
                    key=f"inc_saldo_{_slug_arquivo(disp_lote)}_{_slug_arquivo(fl)}"
                )
                entradas_filiais[fl] = _parse_valor_opcional_enter(txt_val)

            obs_lote = st.text_input("Observação (Opcional):", placeholder="Ex: Complemento em filial específica", key="obs_lote_json")

            if st.button("📥 Salvar Saldos nas Filiais", use_container_width=True, key="btn_incluir_saldo_lote"):
                modo_op = "somar" if modo_lote.startswith("Somar") else "definir"
                ok, resumo_alt = atualizar_saldos_multiplas_filiais(disp_lote, entradas_filiais, modo=modo_op, observacao=obs_lote)
                if ok and resumo_alt:
                    st.session_state["msg_estoque_atualizado"] = f"✅ Saldos atualizados para '{disp_lote}': " + " | ".join(resumo_alt)
                elif ok:
                    st.session_state["msg_estoque_atualizado"] = f"ℹ️ Nenhuma filial alterada para '{disp_lote}'."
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
            eh_amostra_est = _eh_amostra(disp_existente, venc_atual, bool(item_atual.get("eh_amostra", False)) if item_atual else False)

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

            if eh_amostra_est:
                novo_venc_est = st.date_input(
                    "Data de Vencimento (OBRIGATÓRIA para amostra):",
                    value=dt_v_atual,
                    format="DD/MM/YYYY",
                    key=f"dt_venc_est_{_slug_arquivo(disp_existente)}"
                )
                if not novo_venc_est:
                    alerta_aviso("⚠️ Esta amostra precisa de Data de Vencimento válida para ser salva.")
            else:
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

            obs_est = st.text_input("Observação (Opcional):", placeholder="Ex: Recebimento / contagem", key="obs_est_json")
            st.caption(f"Prévia após salvar: **{saldo_atual_est}** → **{int(novo_saldo_previsto)}** em **{filial_est}**")

            confirmar_ajuste = st.checkbox("Confirmo a atualização no displays.json", key="conf_ajuste_est")
            if st.button("🔄 Atualizar Estoque / Foto", use_container_width=True):
                if not confirmar_ajuste:
                    st.warning("Marque a caixa de confirmação antes de salvar.")
                elif eh_amostra_est and not novo_venc_est:
                    alerta_erro("❌ Não é permitido salvar amostra sem Data de Vencimento. Informe a data acima.")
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
                    st.rerun()

    with aba_del_disp:
        st.markdown("#### Apagar Display ou Amostra Específica")
        if not lista_displays:
            st.info("Nenhum display ou amostra cadastrado para excluir.")
        else:
            disp_excluir = st.selectbox("Escolha o item para apagar:", lista_displays, key="disp_del_sel")
            item_del = obter_item_display(dados_displays, disp_excluir) or {}
            saldos_del = item_del.get("saldos_por_filial", {})
            resumo_del_str = ", ".join([f"{fl}: {int(saldos_del.get(fl, 0))}" for fl in TODAS_FILIAIS])
            st.caption(f"Cód. Royal: `{item_del.get('codigo_royal', '-') or '-'}` | Saldos: {resumo_del_str}")

            obs_del = st.text_input("Motivo da exclusão (Opcional):", placeholder="Ex: Cadastro duplicado / amostra encerrada", key="obs_del_json")
            confirmar_del = st.checkbox("Confirmo excluir permanentemente este item", key="conf_del_disp")

            if st.button("🗑️ Apagar Item Selecionado", use_container_width=True, key="btn_apagar_disp"):
                if not confirmar_del:
                    st.warning("Marque a caixa de confirmação antes de apagar.")
                else:
                    ok_del, _ = excluir_display_json(disp_excluir, observacao=obs_del)
                    if ok_del:
                        st.session_state["msg_estoque_atualizado"] = f"🗑️ Item '{disp_excluir}' removido e salvo no GitHub!"
                    st.rerun()

        st.divider()
        st.markdown("#### Limpar Itens Zerados em Todas as Filiais")
        st.caption("Remove do `displays.json` apenas os itens com saldo 0 em todas as filiais (histórico de entradas/saídas/notas permanece salvo).")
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
                st.rerun()
            else:
                st.warning("Preencha o título e o texto do preset.")


# ==============================================================================
# ÁREA 4: HISTÓRICOS E RELATÓRIOS
# ==============================================================================
elif menu_ativo == "4. Históricos e Relatórios":
    col_hf1, col_hf2, col_hf3 = st.columns([2, 1, 1])
    with col_hf1:
        filtro_hist_filial = st.selectbox("Filial:", ["Todas"] + TODAS_FILIAIS, key="hist_filial_sel")
    with col_hf2:
        filtro_hist_dt_ini = st.date_input("Data Inicial:", value=None, format="DD/MM/YYYY", key="hist_dt_ini")
    with col_hf3:
        filtro_hist_dt_fim = st.date_input("Data Final:", value=None, format="DD/MM/YYYY", key="hist_dt_fim")

    filtro_hist_grupo = st.selectbox("Grupo / Fabricante:", ["Todos"] + grupos_cadastrados, key="hist_grupo_sel")

    aba_h_saidas, aba_h_entradas, aba_h_notas = st.tabs([
        "📤 Saídas",
        "📥 Entradas e Ajustes",
        "🧾 Notas Fiscais Recebidas"
    ])

    with aba_h_saidas:
        if not saidas_atuais:
            st.info("Nenhuma saída registrada ainda.")
        else:
            df_s = pd.DataFrame(saidas_atuais)
            if filtro_hist_filial != "Todas" and "filial" in df_s.columns:
                df_s = df_s[df_s["filial"] == filtro_hist_filial]

            opcoes_disp_hs = sorted(df_s["display"].dropna().unique().tolist()) if "display" in df_s.columns else []
            col_hs1, col_hs2 = st.columns(2)
            with col_hs1:
                disp_hs = st.selectbox("Display:", ["Todos"] + opcoes_disp_hs, key="hist_disp_saida")
            with col_hs2:
                busca_hs = st.text_input("Buscar Cliente / Cód. Royal / Recibo:", key="hist_busca_saida").strip().lower()

            if disp_hs != "Todos" and "display" in df_s.columns:
                df_s = df_s[df_s["display"] == disp_hs]
            df_s = _filtrar_dataframe_por_periodo(df_s, filtro_hist_dt_ini, filtro_hist_dt_fim, "data_hora")

            if not df_s.empty:
                if filtro_hist_grupo != "Todos":
                    mask_gs = df_s.apply(
                        lambda r: _normalizar_grupo(r.get("grupo", ""), nome_item=r.get("display", ""), cod_mestre=r.get("codigo_royal", "")) == filtro_hist_grupo,
                        axis=1
                    )
                    df_s = df_s[mask_gs]
                if busca_hs:
                    mask_bs = (
                        df_s.get("codigo_royal", pd.Series("", index=df_s.index)).astype(str).str.lower().str.contains(busca_hs, na=False)
                        | df_s.get("nome_cliente", pd.Series("", index=df_s.index)).astype(str).str.lower().str.contains(busca_hs, na=False)
                        | df_s.get("codigo_cliente", pd.Series("", index=df_s.index)).astype(str).str.lower().str.contains(busca_hs, na=False)
                        | df_s.get("id_recibo", pd.Series("", index=df_s.index)).astype(str).str.lower().str.contains(busca_hs, na=False)
                    )
                    df_s = df_s[mask_bs]

            total_s_qtd = int(df_s["quantidade"].sum()) if not df_s.empty and "quantidade" in df_s.columns else 0
            st.caption(f"Registros: **{len(df_s)}**  |  Total que saiu: **{total_s_qtd}**")
            if df_s.empty:
                st.info("Nenhuma saída encontrada para o filtro selecionado.")
            else:
                cols_s = [c for c in ["data_hora", "id_recibo", "grupo", "codigo_royal", "display", "quantidade", "filial", "codigo_cliente", "nome_cliente", "observacao"] if c in df_s.columns]
                df_s_ex = df_s[cols_s].iloc[::-1]
                st.dataframe(df_s_ex, use_container_width=True, hide_index=True)
                _renderizar_botoes_exportacao(df_s_ex, f"historico_saidas_{_slug_arquivo(filtro_hist_filial)}", "exp_h_saidas")

    with aba_h_entradas:
        if not entradas_atuais:
            st.info("Nenhuma entrada ou ajuste registrado ainda.")
        else:
            df_e = pd.DataFrame(entradas_atuais)
            if filtro_hist_filial != "Todas" and "filial" in df_e.columns:
                df_e = df_e[df_e["filial"] == filtro_hist_filial]

            opcoes_disp_he = sorted(df_e["display"].dropna().unique().tolist()) if "display" in df_e.columns else []
            col_he1, col_he2 = st.columns(2)
            with col_he1:
                disp_he = st.selectbox("Display:", ["Todos"] + opcoes_disp_he, key="hist_disp_entrada")
            with col_he2:
                busca_he = st.text_input("Buscar Cód. Royal / Operação / Obs:", key="hist_busca_entrada").strip().lower()

            if disp_he != "Todos" and "display" in df_e.columns:
                df_e = df_e[df_e["display"] == disp_he]
            df_e = _filtrar_dataframe_por_periodo(df_e, filtro_hist_dt_ini, filtro_hist_dt_fim, "data_hora")

            if not df_e.empty:
                if filtro_hist_grupo != "Todos":
                    mask_ge = df_e.apply(
                        lambda r: _normalizar_grupo(r.get("grupo", ""), nome_item=r.get("display", ""), cod_mestre=r.get("codigo_royal", "")) == filtro_hist_grupo,
                        axis=1
                    )
                    df_e = df_e[mask_ge]
                if busca_he:
                    mask_be = (
                        df_e.get("codigo_royal", pd.Series("", index=df_e.index)).astype(str).str.lower().str.contains(busca_he, na=False)
                        | df_e.get("tipo_operacao", pd.Series("", index=df_e.index)).astype(str).str.lower().str.contains(busca_he, na=False)
                        | df_e.get("observacao", pd.Series("", index=df_e.index)).astype(str).str.lower().str.contains(busca_he, na=False)
                    )
                    df_e = df_e[mask_be]

            var_liq = int(df_e["diferenca"].sum()) if not df_e.empty and "diferenca" in df_e.columns else 0
            st.caption(f"Registros: **{len(df_e)}**  |  Variação líquida: **{var_liq:+d}**")
            if df_e.empty:
                st.info("Nenhuma entrada ou ajuste encontrado para o filtro selecionado.")
            else:
                cols_e = [c for c in ["data_hora", "tipo_operacao", "grupo", "codigo_royal", "display", "filial", "saldo_anterior", "diferenca", "saldo_novo", "observacao"] if c in df_e.columns]
                df_e_ex = df_e[cols_e].iloc[::-1]
                st.dataframe(df_e_ex, use_container_width=True, hide_index=True)
                _renderizar_botoes_exportacao(df_e_ex, f"historico_entradas_{_slug_arquivo(filtro_hist_filial)}", "exp_h_entradas")

    with aba_h_notas:
        if not notas_atuais:
            st.info("Nenhuma nota fiscal lançada ainda.")
        else:
            df_n = pd.DataFrame(notas_atuais)
            if filtro_hist_filial != "Todas" and "filial" in df_n.columns:
                df_n = df_n[df_n["filial"] == filtro_hist_filial]

            busca_hn = st.text_input("Buscar Nº da Nota / Material / Fornecedor:", key="hist_busca_nota").strip().lower()
            dt_n_p = pd.to_datetime(df_n.get("data", ""), format="%d/%m/%Y", errors="coerce").dt.date
            mask_hn = pd.Series(True, index=df_n.index)
            if filtro_hist_dt_ini is not None:
                mask_hn &= dt_n_p.isna() | (dt_n_p >= filtro_hist_dt_ini)
            if filtro_hist_dt_fim is not None:
                mask_hn &= dt_n_p.isna() | (dt_n_p <= filtro_hist_dt_fim)

            if not df_n.empty:
                def _match_hn(row):
                    if filtro_hist_grupo != "Todos":
                        gs_r = [
                            _normalizar_grupo(it_n.get("grupo", ""), nome_item=it_n.get("material_lote", ""), cod_mestre=it_n.get("cod_mestre", ""), forn=it_n.get("forn", ""))
                            for it_n in row.get("itens", [])
                        ]
                        if filtro_hist_grupo not in gs_r and filtro_hist_grupo not in str(row.get("grupo", "")):
                            return False
                    if not busca_hn:
                        return True
                    if busca_hn in str(row.get("nota", "")).lower() or busca_hn in str(row.get("observacao", "")).lower():
                        return True
                    for it_n in row.get("itens", []):
                        if (
                            busca_hn in str(it_n.get("material_lote", "")).lower()
                            or busca_hn in str(it_n.get("cod_mestre", "")).lower()
                            or busca_hn in str(it_n.get("forn", "")).lower()
                        ):
                            return True
                    return False
                mask_hn &= df_n.apply(_match_hn, axis=1)

            df_n_filt = df_n[mask_hn]
            total_n_un = int(df_n_filt["total_qtd"].sum()) if not df_n_filt.empty and "total_qtd" in df_n_filt.columns else 0
            st.caption(f"Notas: **{len(df_n_filt)}**  |  Total de unidades: **{total_n_un}**")

            if df_n_filt.empty:
                st.info("Nenhuma nota encontrada para o filtro selecionado.")
            else:
                cols_n_res = [c for c in ["data", "nota", "filial", "grupo", "qtd_itens", "total_qtd", "observacao", "data_hora_registro"] if c in df_n_filt.columns]
                st.dataframe(df_n_filt[cols_n_res].iloc[::-1], use_container_width=True, hide_index=True)

                linhas_hn_itens = []
                for _, r_n in df_n_filt.iloc[::-1].iterrows():
                    for it_n in r_n.get("itens", []):
                        grp_n = _normalizar_grupo(it_n.get("grupo", ""), nome_item=it_n.get("material_lote", ""), cod_mestre=it_n.get("cod_mestre", ""), forn=it_n.get("forn", ""))
                        if filtro_hist_grupo != "Todos" and grp_n != filtro_hist_grupo:
                            continue
                        venc_n = it_n.get("data_vencimento", "")
                        _, prazo_n = _status_vencimento(venc_n)
                        linhas_hn_itens.append({
                            "Data": r_n.get("data", ""),
                            "Nota": r_n.get("nota", ""),
                            "Filial": r_n.get("filial", ""),
                            "Grupo": grp_n,
                            "Material/Lote": it_n.get("material_lote", ""),
                            "Cód. Mestre": it_n.get("cod_mestre", ""),
                            "Forn": it_n.get("forn", ""),
                            "Qtd": it_n.get("qtd", 0),
                            "Vencimento": venc_n or "-",
                            "Prazo": prazo_n
                        })
                if linhas_hn_itens:
                    df_hn_it = pd.DataFrame(linhas_hn_itens)
                    st.markdown("#### Itens das Notas Filtradas")
                    st.dataframe(df_hn_it, use_container_width=True, hide_index=True)
                    _renderizar_botoes_exportacao(df_hn_it, f"notas_itens_{_slug_arquivo(filtro_hist_filial)}", "exp_h_notas_itens")


# ==============================================================================
# ÁREA 5: MAPA (ONDE TENHO ESTOQUE / ONDE FOI ENVIADO)
# ==============================================================================
elif menu_ativo == "5. Mapa (Estoque e Envios)":
    st.subheader("🗺️ Mapa de Estoque nas Filiais e Envios Realizados")
    st.caption("Selecione um ou mais itens, tipo (Materiais / Amostras / Todos) e o que deseja visualizar no mapa.")

    col_mp1, col_mp2 = st.columns([2, 2])
    with col_mp1:
        tipo_item_mapa = st.selectbox(
            "Tipo de item:",
            ["Todos", "Apenas Amostras", "Apenas Materiais"],
            key="mapa_tipo_item"
        )
    with col_mp2:
        camada_mapa = st.multiselect(
            "O que pingar no mapa:",
            ["Estoque nas Filiais", "Envios Realizados (Clientes)"],
            default=["Estoque nas Filiais", "Envios Realizados (Clientes)"],
            key="mapa_camadas_sel"
        )

    opcoes_itens_mapa = []
    for it in dados_displays:
        nome_m = it.get("nome", "")
        venc_m = it.get("data_vencimento", "")
        eh_am_m = _eh_amostra(nome_m, venc_m, bool(it.get("eh_amostra", False)))
        if tipo_item_mapa == "Apenas Amostras" and not eh_am_m:
            continue
        if tipo_item_mapa == "Apenas Materiais" and eh_am_m:
            continue
        opcoes_itens_mapa.append(nome_m)

    itens_selecionados_mapa = st.multiselect(
        "Selecione um ou mais materiais/amostras (vazio = todos do filtro):",
        options=opcoes_itens_mapa,
        default=[],
        key="mapa_itens_multisel"
    )
    alvo_itens_set = set(itens_selecionados_mapa) if itens_selecionados_mapa else set(opcoes_itens_mapa)

    buscar_end_exato = st.checkbox(
        "Buscar coordenadas exatas de endereço pela internet quando faltar na planilha/JSON",
        value=False,
        key="mapa_geo_rede"
    )

    try:
        df_cli_mapa = carregar_planilha()
    except Exception:
        df_cli_mapa = pd.DataFrame()

    mapa_cli_info = {}
    if not df_cli_mapa.empty and "CÓDIGO" in df_cli_mapa.columns:
        for _, r_c in df_cli_mapa.iterrows():
            try:
                cod_c = int(r_c["CÓDIGO"])
                mapa_cli_info[cod_c] = {
                    "nome": str(r_c.get("NOME", "") or ""),
                    "endereco": str(r_c.get("ENDEREÇO", "") or ""),
                    "bairro": str(r_c.get("BAIRRO", "") or ""),
                    "cidade": str(r_c.get("CIDADE", "") or ""),
                    "uf": str(r_c.get("UF", "") or ""),
                }
            except Exception:
                continue

    mapa_coords_xlsx, status_xlsx = carregar_coordenadas_clientes_xlsx(ARQUIVO_XLSX_COORDENADAS)
    if status_xlsx != "ok":
        st.caption(f"ℹ️ `{ARQUIVO_XLSX_COORDENADAS}` ({status_xlsx}) — usando `coordenadas_clientes.json`, cidades e apoio online.")

    pontos_mapa = []
    clientes_sem_coord_detectados = {}

    if "Estoque nas Filiais" in camada_mapa:
        for it in dados_displays:
            nome_d = it.get("nome", "")
            if nome_d not in alvo_itens_set:
                continue
            saldos_d = it.get("saldos_por_filial", {})
            for fl in TODAS_FILIAIS:
                qtd_fl = int(saldos_d.get(fl, 0))
                if qtd_fl <= 0:
                    continue
                coord, origem_coord = obter_coordenadas_ponto(cidade=fl, uf="", permitir_rede=buscar_end_exato)
                if coord:
                    pontos_mapa.append({
                        "Camada": "Estoque Filial",
                        "Local": f"Filial {fl}",
                        "Item": nome_d,
                        "Quantidade": qtd_fl,
                        "Precisão": origem_coord,
                        "lat": coord[0],
                        "lon": coord[1]
                    })

    if "Envios Realizados (Clientes)" in camada_mapa:
        for s_reg in saidas_atuais:
            nome_s = str(s_reg.get("display", "") or "").strip().upper()
            if nome_s not in alvo_itens_set:
                continue
            qtd_s = int(s_reg.get("quantidade", 0))
            cod_cli_s = s_reg.get("codigo_cliente")
            cod_int_s = int(cod_cli_s) if str(cod_cli_s or "").isdigit() else None
            info_c = mapa_cli_info.get(cod_int_s) if cod_int_s is not None else None

            end_c = info_c["endereco"] if info_c else ""
            bai_c = info_c["bairro"] if info_c else ""
            cid_c = info_c["cidade"] if info_c else str(s_reg.get("filial", "") or "")
            uf_c = info_c["uf"] if info_c else ""

            coord = None
            origem_coord = "Sem coordenada"

            if cod_int_s is not None and str(cod_int_s) in coords_json_atuais:
                reg_cj = coords_json_atuais[str(cod_int_s)]
                lat_j = _converter_float_coordenada(reg_cj.get("latitude"))
                lon_j = _converter_float_coordenada(reg_cj.get("longitude"))
                if lat_j is not None and lon_j is not None:
                    coord = (lat_j, lon_j)
                    origem_coord = "JSON próprio"

            if not coord and cod_int_s is not None and cod_int_s in mapa_coords_xlsx:
                coord = mapa_coords_xlsx[cod_int_s]
                origem_coord = "Planilha coordenadas"
            elif not coord and cod_int_s is not None:
                clientes_sem_coord_detectados[cod_int_s] = str(s_reg.get("nome_cliente") or (info_c["nome"] if info_c else f"Cliente {cod_int_s}"))

            if not coord:
                coord, origem_coord = obter_coordenadas_ponto(
                    endereco=end_c,
                    bairro=bai_c,
                    cidade=cid_c,
                    uf=uf_c,
                    permitir_rede=buscar_end_exato
                )

            if coord:
                pontos_mapa.append({
                    "Camada": "Envio Cliente",
                    "Local": f"{cod_cli_s} - {s_reg.get('nome_cliente', 'Cliente')} ({cid_c or s_reg.get('filial', '')})",
                    "Item": nome_s,
                    "Quantidade": qtd_s,
                    "Precisão": origem_coord,
                    "lat": coord[0],
                    "lon": coord[1]
                })

    if not pontos_mapa:
        st.info("Nenhum ponto encontrado para os filtros selecionados (verifique se há estoque > 0 ou envios registrados para os itens escolhidos).")
    else:
        df_pontos = pd.DataFrame(pontos_mapa)
        st.caption(f"Pontos plotados: **{len(df_pontos)}**  |  Total de unidades representadas: **{int(df_pontos['Quantidade'].sum())}**")

        estilo_mapa_base = st.radio(
            "Estilo do mapa:",
            ["Mapa Claro (Estilo Google/Rua)", "Mapa Escuro"],
            horizontal=True,
            key="mapa_estilo_base_sel"
        )

        renderizou_folium = False
        try:
            import folium
            import streamlit.components.v1 as components

            lat_media = float(df_pontos["lat"].mean())
            lon_media = float(df_pontos["lon"].mean())

            tiles_url = (
                "https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png"
                if estilo_mapa_base.startswith("Mapa Claro")
                else "https://server.arcgisonline.com/ArcGIS/rest/services/Canvas/World_Dark_Gray_Base/MapServer/tile/{z}/{y}/{x}"
            )
            tiles_attr = (
                "&copy; OpenStreetMap contributors"
                if estilo_mapa_base.startswith("Mapa Claro")
                else "Tiles &copy; Esri &mdash; Esri, DeLorme, NAVTEQ"
            )

            m = folium.Map(location=[lat_media, lon_media], zoom_start=7, tiles=tiles_url, attr=tiles_attr, control_scale=True)

            bounds = []
            for _, pt in df_pontos.iterrows():
                lat_p = float(pt["lat"])
                lon_p = float(pt["lon"])
                bounds.append([lat_p, lon_p])

                is_filial = pt["Camada"] == "Estoque Filial"
                cor_pin = "#7B1FA2" if is_filial else "#D32F2F"
                borda_pin = "#FFFFFF"
                qtd_txt = int(pt["Quantidade"])

                popup_html = (
                    f"<div style='font-family: Arial, sans-serif; font-size: 12px; min-width: 180px;'>"
                    f"<div style='font-weight: bold; color: {cor_pin}; margin-bottom: 4px;'>{pt['Camada']}</div>"
                    f"<b>Local:</b> {pt['Local']}<br>"
                    f"<b>Item:</b> {pt['Item']}<br>"
                    f"<b>Quantidade:</b> <b>{qtd_txt}</b><br>"
                    f"<span style='color:#666;'>({pt['Precisão']})</span>"
                    f"</div>"
                )

                pin_html = f"""
                <div style="
                    position: relative;
                    display: flex;
                    flex-direction: column;
                    align-items: center;
                    transform: translate(-50%, -100%);
                ">
                    <div style="
                        background-color: {cor_pin};
                        color: #FFFFFF;
                        border: 2px solid {borda_pin};
                        border-radius: 14px;
                        padding: 3px 8px;
                        font-size: 11px;
                        font-weight: 800;
                        font-family: Arial, sans-serif;
                        box-shadow: 0 3px 8px rgba(0,0,0,0.45);
                        white-space: nowrap;
                    ">
                        {qtd_txt} un.
                    </div>
                    <div style="
                        width: 0;
                        height: 0;
                        border-left: 7px solid transparent;
                        border-right: 7px solid transparent;
                        border-top: 10px solid {cor_pin};
                        margin-top: -1px;
                        filter: drop-shadow(0 2px 2px rgba(0,0,0,0.35));
                    "></div>
                </div>
                """

                folium.Marker(
                    location=[lat_p, lon_p],
                    icon=folium.DivIcon(html=pin_html, icon_size=(0, 0), icon_anchor=(0, 0)),
                    popup=folium.Popup(popup_html, max_width=300),
                    tooltip=f"{pt['Camada']} | {pt['Local']} | {pt['Item']} ({qtd_txt} un.)"
                ).add_to(m)

            if len(bounds) > 1:
                m.fit_bounds(bounds, padding=(30, 30))

            components.html(m._repr_html_(), height=480)
            renderizou_folium = True
        except Exception:
            renderizou_folium = False

        if not renderizou_folium:
            st.map(df_pontos[["lat", "lon"]])

        st.markdown("#### 📋 Pontos Exibidos no Mapa")
        st.dataframe(
            df_pontos[["Camada", "Local", "Item", "Quantidade", "Precisão"]],
            use_container_width=True,
            hide_index=True
        )

    st.divider()
    with st.expander("📍 Atualizar Coordenadas de Cliente no JSON (`coordenadas_clientes.json`)"):
        if clientes_sem_coord_detectados:
            st.caption(
                "Clientes sem coordenada na planilha nem no JSON: "
                + ", ".join([f"{c} ({n})" for c, n in list(clientes_sem_coord_detectados.items())[:8]])
            )
        else:
            st.caption("Cadastre ou atualize latitude e longitude de qualquer cliente diretamente no `coordenadas_clientes.json` no GitHub.")

        opcoes_cli_coord = []
        if not df_cli_mapa.empty and "CÓDIGO" in df_cli_mapa.columns:
            for _, rc in df_cli_mapa.iterrows():
                try:
                    ci = int(rc["CÓDIGO"])
                    opcoes_cli_coord.append(f"{ci} - {str(rc.get('NOME', '')).strip()}")
                except Exception:
                    continue

        if opcoes_cli_coord:
            cli_coord_sel = st.selectbox("Cliente:", opcoes_cli_coord, key="sel_cli_coord_json")
            cod_cli_coord = int(cli_coord_sel.split(" - ")[0])
            nome_cli_coord = cli_coord_sel.split(" - ", 1)[1] if " - " in cli_coord_sel else ""
        else:
            cod_cli_coord_txt = st.text_input("Código do Cliente:", placeholder="Ex: 17129", key="txt_cli_coord_json")
            cod_cli_coord = int(cod_cli_coord_txt) if cod_cli_coord_txt.strip().isdigit() else None
            nome_cli_coord = ""

        coord_atual_reg = coords_json_atuais.get(str(cod_cli_coord), {}) if cod_cli_coord is not None else {}
        col_la, col_lo = st.columns(2)
        with col_la:
            lat_input_txt = st.text_input(
                "Latitude:",
                value=str(coord_atual_reg.get("latitude", "")),
                placeholder="Ex: -21.7878",
                key="lat_cli_coord_json"
            )
        with col_lo:
            lon_input_txt = st.text_input(
                "Longitude:",
                value=str(coord_atual_reg.get("longitude", "")),
                placeholder="Ex: -46.5614",
                key="lon_cli_coord_json"
            )

        if st.button("💾 Salvar Coordenada no JSON", use_container_width=True, key="btn_salvar_coord_json"):
            lat_val = _converter_float_coordenada(lat_input_txt)
            lon_val = _converter_float_coordenada(lon_input_txt)
            if cod_cli_coord is None:
                st.warning("Selecione ou informe um código de cliente válido.")
            elif lat_val is None or lon_val is None:
                st.warning("Informe valores numéricos válidos para Latitude e Longitude.")
            else:
                ok_cj = salvar_coordenada_cliente_json(cod_cli_coord, lat_val, lon_val, nome_cliente=nome_cli_coord)
                if ok_cj:
                    st.session_state["msg_estoque_atualizado"] = f"📍 Coordenada salva em coordenadas_clientes.json para o cliente {cod_cli_coord}!"
                st.rerun()


# ==============================================================================
# ÁREA DISCRETA NO FIM: COR DO TEMA, STATUS E SINCRONIZAÇÃO GITHUB
# ==============================================================================
st.divider()
with st.expander("🎨 Cor do Sistema e Status da Persistência (GitHub)"):
    nova_cor_sel = st.selectbox(
        "Cor do sistema (travado em Roxo até você alterar):",
        options=list(PALETAS_CORES.keys()),
        index=list(PALETAS_CORES.keys()).index(cor_nome_ativa) if cor_nome_ativa in PALETAS_CORES else 0,
        key="seletor_cor_sistema"
    )
    if nova_cor_sel != cor_nome_ativa:
        st.session_state["cor_tema_travada"] = nova_cor_sel
        st.rerun()

    st.divider()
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

    if notas_atuais is None:
        notas_atuais = carregar_notas_json()
    if saidas_atuais is None:
        saidas_atuais = carregar_saidas_json()
    if entradas_atuais is None:
        entradas_atuais = carregar_entradas_json()
    if coords_json_atuais is None:
        coords_json_atuais = carregar_coordenadas_json()
    if presets_email is None:
        presets_email = carregar_presets_json()

    aba_t_notas, aba_t_saidas, aba_t_entradas, aba_t_disp, aba_t_coords, aba_t_preset = st.tabs([
        "🧾 Notas Fiscais (JSON)",
        "📤 Saídas (JSON)",
        "📥 Entradas/Ajustes (JSON)",
        "📦 Displays (JSON)",
        "📍 Coordenadas (JSON)",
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

    with aba_t_coords:
        st.write("Total de clientes em coordenadas_clientes.json:", len(coords_json_atuais))
        st.json(coords_json_atuais)

    with aba_t_preset:
        st.json(presets_email)

renderizar_rodape()
