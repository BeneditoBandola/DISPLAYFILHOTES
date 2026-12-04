import streamlit as st
import pandas as pd
from fpdf import FPDF
from datetime import datetime
from zoneinfo import ZoneInfo
import json
import os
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

# --- ESTILIZAÇÃO DO TEMA ---
st.markdown("""
    <style>
    .stApp { background-color: #FFFFFF !important; }
    h1, h2, h3, p, label, .stMarkdown * { color: #000000 !important; }
    
    div[data-baseweb="select"] > div, input, textarea {
        background-color: #FFFFFF !important;
        color: #000000 !important;
        border: 1px solid #CCCCCC !important;
    }
    
    ul[data-baseweb="menu"] { background-color: #FFFFFF !important; }
    li[data-baseweb="menu-item"], li[data-baseweb="menu-item"] * { color: #000000 !important; }
    
    div.stButton > button { background-color: #D32F2F !important; border: none !important; font-weight: bold; }
    div.stButton > button * { color: #FFFFFF !important; }
    div.stButton > button:hover { background-color: #B71C1C !important; }
    div[data-testid="stCheckbox"] span { color: #000000 !important; font-weight: bold; }
    
    /* Ajuste para botões de rádio (Opções de Busca) */
    div[role="radiogroup"] label { color: #000000 !important; }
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

ARQUIVO_JSON_DISPLAYS = "displays.json"
ARQUIVO_JSON_SAIDAS = "saidas_displays.json"
ARQUIVO_TXT_LEGADO = "displays.txt"
DISPLAYS_NO_CODIGO = ["DISPLAY MINI CLIENTES - FILHOTES", "DISPLAY SLIM WET"]

# --- FUNÇÕES DE CARREGAMENTO E PERSISTÊNCIA (JSON + MIGRAÇÃO) ---
@st.cache_data
def carregar_planilha():
    df = pd.read_csv("clientes base atualizado 14112026.csv", sep=None, engine='python', encoding='utf-8-sig')
    df.columns = df.columns.str.strip() 
    return df

def _estrutura_padrao_item(nome, codigo_royal="", saldo_inicial=0, filial_inicial=None, imagem=None):
    saldos = {filial: 0 for filial in TODAS_FILIAIS}
    if filial_inicial in saldos:
        saldos[filial_inicial] = int(saldo_inicial)
    return {
        "codigo_royal": str(codigo_royal or "").strip().upper(),
        "nome": nome.strip().upper(),
        "imagem": imagem,
        "saldos_por_filial": saldos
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
            saldos_originais = item.get("saldos_por_filial", {})
            saldos = {}
            for filial in TODAS_FILIAIS:
                val = saldos_originais.get(filial, 0)
                try:
                    saldos[filial] = int(val)
                except (ValueError, TypeError):
                    saldos[filial] = 0
            imagem = item.get("imagem")
            if nome == "DISPLAY MINI CLIENTES - FILHOTES" and not imagem:
                imagem = "display.png"
            normalizados.append({
                "codigo_royal": codigo_royal,
                "nome": nome,
                "imagem": imagem,
                "saldos_por_filial": saldos
            })
    return normalizados

def salvar_displays_json(dados):
    with open(ARQUIVO_JSON_DISPLAYS, "w", encoding="utf-8") as f:
        json.dump(dados, f, ensure_ascii=False, indent=2)

def carregar_e_sincronizar_displays():
    if os.path.exists(ARQUIVO_JSON_DISPLAYS):
        try:
            with open(ARQUIVO_JSON_DISPLAYS, "r", encoding="utf-8") as f:
                raw = json.load(f)
            dados = _normalizar_dados_json(raw)
        except Exception:
            dados = []
    else:
        dados = []

    nomes_existentes = {item["nome"] for item in dados}
    alterado = not os.path.exists(ARQUIVO_JSON_DISPLAYS)

    # 1. Garante itens fixos que estavam no código
    for nome_fixo in DISPLAYS_NO_CODIGO:
        nome_upper = nome_fixo.strip().upper()
        if nome_upper not in nomes_existentes:
            img = "display.png" if nome_upper == "DISPLAY MINI CLIENTES - FILHOTES" else None
            dados.append(_estrutura_padrao_item(nome_upper, imagem=img))
            nomes_existentes.add(nome_upper)
            alterado = True

    # 2. Transfere itens que existiam no arquivo antigo displays.txt (se houver)
    if os.path.exists(ARQUIVO_TXT_LEGADO):
        with open(ARQUIVO_TXT_LEGADO, "r", encoding="utf-8") as f:
            for linha in f:
                nome_txt = linha.strip().upper()
                if nome_txt and nome_txt not in nomes_existentes:
                    dados.append(_estrutura_padrao_item(nome_txt))
                    nomes_existentes.add(nome_txt)
                    alterado = True

    if alterado:
        salvar_displays_json(dados)

    return dados

def upsert_display_json(codigo_royal, nome_display, filial, saldo):
    dados = carregar_e_sincronizar_displays()
    nome_upper = nome_display.strip().upper()
    royal_upper = str(codigo_royal or "").strip().upper()
    saldo_int = int(saldo)

    for item in dados:
        if item["nome"] == nome_upper:
            if royal_upper:
                item["codigo_royal"] = royal_upper
            item["saldos_por_filial"][filial] = saldo_int
            salvar_displays_json(dados)
            return "atualizado"

    img = "display.png" if nome_upper == "DISPLAY MINI CLIENTES - FILHOTES" else None
    dados.append(_estrutura_padrao_item(
        nome_upper,
        codigo_royal=royal_upper,
        saldo_inicial=saldo_int,
        filial_inicial=filial,
        imagem=img
    ))
    salvar_displays_json(dados)
    return "criado"

def atualizar_estoque_existente(nome_display, filial, novo_saldo=None, acrescimo=None, novo_codigo_royal=None):
    dados = carregar_e_sincronizar_displays()
    for item in dados:
        if item["nome"] == nome_display:
            if novo_codigo_royal is not None and novo_codigo_royal.strip():
                item["codigo_royal"] = novo_codigo_royal.strip().upper()
            saldo_atual = int(item["saldos_por_filial"].get(filial, 0))
            if acrescimo is not None:
                item["saldos_por_filial"][filial] = max(0, saldo_atual + int(acrescimo))
            elif novo_saldo is not None:
                item["saldos_por_filial"][filial] = max(0, int(novo_saldo))
            salvar_displays_json(dados)
            return True
    return False

def baixar_saldo_display(nome_display, filial, qtd=1):
    dados = carregar_e_sincronizar_displays()
    for item in dados:
        if item["nome"] == nome_display:
            saldo_atual = int(item["saldos_por_filial"].get(filial, 0))
            item["saldos_por_filial"][filial] = max(0, saldo_atual - int(qtd))
            salvar_displays_json(dados)
            return item["saldos_por_filial"][filial]
    return 0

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

def carregar_saidas_json():
    if not os.path.exists(ARQUIVO_JSON_SAIDAS):
        with open(ARQUIVO_JSON_SAIDAS, "w", encoding="utf-8") as f:
            json.dump([], f, ensure_ascii=False, indent=2)
        return []
    try:
        with open(ARQUIVO_JSON_SAIDAS, "r", encoding="utf-8") as f:
            dados = json.load(f)
        return dados if isinstance(dados, list) else []
    except Exception:
        return []

def registrar_saida_json(registro):
    saidas = carregar_saidas_json()
    saidas.append(registro)
    with open(ARQUIVO_JSON_SAIDAS, "w", encoding="utf-8") as f:
        json.dump(saidas, f, ensure_ascii=False, indent=2)


# --- FUNÇÃO DE ENVIO DE E-MAIL ---
def enviar_email_gmail(destinatarios, cc_list, assunto, nome_cliente, codigo_cliente, endereco_completo, caminho_pdf, tipo_display, quantidade=1, codigo_royal="", observacao="", is_test=False):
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
        
        html = """<html><body style="font-family: Arial, sans-serif; color: #333; line-height: 1.5;">"""
        
        if is_test:
            html += """
            <div style="background-color: #ffebee; border: 2px solid #b71c1c; padding: 15px; border-radius: 8px; text-align: center; margin-bottom: 20px;">
                <h2 style="color: #b71c1c; margin: 0;">⚠️ TESTE DE SISTEMA ⚠️</h2>
                <p style="color: #b71c1c; font-weight: bold; margin: 10px 0 0 0;">POR FAVOR, NÃO ENVIE NENHUM MATERIAL. ESTE É APENAS UM TESTE.</p>
            </div>
            """
            
        info_royal = f" (Cód. Royal: <b>{codigo_royal}</b>)" if codigo_royal else ""
        texto_qtd = f"<b>{quantidade}x {tipo_display.lower()}</b>" if quantidade > 1 else f"o <b>{tipo_display.lower()}</b>"
        
        html += f"""
            <p>
              {saudacao},<br><br>
              Por favor, quando possível, vai ter um pedido para este cliente:<br>
              <b>{codigo_cliente} - {nome_cliente}</b><br>
              <b>Endereço de Entrega:</b> {endereco_completo}<br><br>
              Poderia enviar {texto_qtd}{info_royal} com a carga por favor?<br><br>
        """
        
        if observacao.strip():
            html += f"<p style='color: #D32F2F; font-weight: bold; border-left: 4px solid #D32F2F; padding-left: 10px;'>⚠️ Observação: {observacao}</p><br>"
            
        html += "Obrigado!</p>"
        
        # A imagem será inserida SOMENTE se o display for o de Filhotes
        imagem_path = None
        if tipo_display == "DISPLAY MINI CLIENTES - FILHOTES":
            if os.path.exists("display.png"):
                imagem_path = "display.png"
            elif os.path.exists("display.jpg"):
                imagem_path = "display.jpg"

        if imagem_path:
            html += '<br><img src="cid:img_display" style="max-width: 250px; border-radius: 8px; border: 1px solid #ccc;"><br>'
            
        html += "</body></html>"
        msg_alt.attach(MIMEText(html, 'html'))
        
        if imagem_path:
            with open(imagem_path, 'rb') as img_file:
                img_mime = MIMEImage(img_file.read())
                img_mime.add_header('Content-ID', '<img_display>')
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
    def criar_via(self, via, cliente, id_recibo, data_hora, filial, tipo_display, quantidade=1, codigo_royal=""):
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
        
        self.set_x(10)
        self.set_font('Arial', 'B', 10)
        
        royal_txt = f" [{codigo_royal}]" if codigo_royal else ""
        descricao_item = f" {tipo_display}{royal_txt}".encode('latin-1', 'replace').decode('latin-1')
        self.cell(160, 10, descricao_item, border=1)
        self.cell(30, 10, f'{int(quantidade)}', border=1, ln=1, align='C')
        
        self.ln(25)
            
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
st.title("📦 Emissão Rápida - Display")

if not os.path.exists("logo.png") and not os.path.exists("logo.jpg"):
    alerta_aviso("⚠️ O logotipo não foi encontrado no sistema. Suba um arquivo com o nome 'logo.png' ou 'logo.jpg' no GitHub para que ele apareça no PDF.")

try:
    df_clientes = carregar_planilha()
except FileNotFoundError:
    alerta_erro("❌ O arquivo de clientes não foi encontrado.")
    st.stop()

dados_displays = carregar_e_sincronizar_displays()
lista_displays = [item["nome"] for item in dados_displays]

with st.expander("🧪 Teste rápido de leitura dos arquivos JSON"):
    st.write("Caminho atual:", os.getcwd())
    st.write("displays.json existe?", os.path.exists(ARQUIVO_JSON_DISPLAYS))
    if os.path.exists(ARQUIVO_JSON_DISPLAYS):
        st.write(
            "Última alteração displays.json:",
            datetime.fromtimestamp(os.path.getmtime(ARQUIVO_JSON_DISPLAYS), TZ_BR).strftime("%d/%m/%Y %H:%M:%S")
        )
        st.json(dados_displays)

    st.write("saidas_displays.json existe?", os.path.exists(ARQUIVO_JSON_SAIDAS))
    if os.path.exists(ARQUIVO_JSON_SAIDAS):
        st.write(
            "Última alteração saidas_displays.json:",
            datetime.fromtimestamp(os.path.getmtime(ARQUIVO_JSON_SAIDAS), TZ_BR).strftime("%d/%m/%Y %H:%M:%S")
        )
        st.json(carregar_saidas_json())

if "msg_estoque_atualizado" in st.session_state:
    alerta_sucesso(st.session_state.pop("msg_estoque_atualizado"))

# --- CADASTRAR NOVO DISPLAY OU ATUALIZAR ESTOQUE DE DISPLAY EXISTENTE ---
with st.expander("📋 Cadastrar Display ou Atualizar Estoque (Código Royal, Nome, Filial e Saldo)", expanded="manter_expander_estoque" in st.session_state):
    aba_cad, aba_est = st.tabs(["➕ Novo / Salvar Display", "🔄 Atualizar Estoque Existente"])

    with aba_cad:
        c1, c2 = st.columns([1, 2])
        with c1:
            royal_cad = st.text_input("Código Royal:", placeholder="Ex: 10452", key="royal_cad_json")
        with c2:
            novo_display_input = st.text_input("Nome do material/display:", placeholder="Ex: DISPLAY NOVO MODELO", key="novo_display_json")

        c3, c4 = st.columns([2, 1])
        with c3:
            filial_cadastro = st.selectbox("Filial:", TODAS_FILIAIS, key="filial_display_json")
        with c4:
            saldo_cadastro = st.number_input("Saldo:", min_value=0, step=1, value=0, key="saldo_display_json")

        if st.button("💾 Salvar no displays.json", use_container_width=True):
            if novo_display_input.strip():
                status = upsert_display_json(royal_cad, novo_display_input, filial_cadastro, saldo_cadastro)
                if status == "criado":
                    st.session_state["msg_estoque_atualizado"] = f"✅ Display cadastrado em {filial_cadastro} com saldo {int(saldo_cadastro)}!"
                else:
                    st.session_state["msg_estoque_atualizado"] = f"✅ Display atualizado em {filial_cadastro} com saldo {int(saldo_cadastro)}!"
                st.session_state["manter_expander_estoque"] = True
                st.rerun()
            else:
                st.warning("Digite o nome do material/display.")

    with aba_est:
        if not lista_displays:
            st.info("Nenhum display cadastrado ainda.")
        else:
            disp_existente = st.selectbox("Escolha o display já cadastrado:", lista_displays, key="disp_est_sel")
            item_atual = obter_item_display(dados_displays, disp_existente)
            royal_atual = item_atual.get("codigo_royal", "") if item_atual else ""

            filial_est = st.selectbox("Filial para atualizar:", TODAS_FILIAIS, key="filial_est_sel")
            saldo_atual_est = obter_saldo_display(dados_displays, disp_existente, filial_est)
            st.info(f"**Código Royal atual:** {royal_atual or 'Não informado'}  |  **Saldo atual em {filial_est}:** **{saldo_atual_est}**")

            royal_edit = st.text_input("Código Royal (opcional — deixe em branco para manter):", value=royal_atual, key="royal_est_edit")
            tipo_ajuste = st.radio("Como deseja atualizar o saldo?", ["Somar entrada (+)", "Definir saldo exato (=)"], horizontal=True, key="tipo_ajuste_est")

            if tipo_ajuste == "Somar entrada (+)":
                qtd_entrada = st.number_input("Quantidade de entrada:", min_value=0, step=1, value=0, key="qtd_entrada_est")
                novo_saldo_previsto = saldo_atual_est + int(qtd_entrada)
            else:
                novo_saldo_previsto = st.number_input("Novo saldo exato:", min_value=0, step=1, value=saldo_atual_est, key="novo_saldo_exato_est")

            st.caption(f"Prévia após salvar: **{saldo_atual_est}** → **{int(novo_saldo_previsto)}** em **{filial_est}**")

            confirmar_ajuste = st.checkbox("Confirmo a atualização do estoque no displays.json", key="conf_ajuste_est")
            if st.button("🔄 Atualizar Estoque", use_container_width=True):
                if not confirmar_ajuste:
                    st.warning("Marque a caixa de confirmação antes de atualizar o estoque.")
                else:
                    atualizar_estoque_existente(
                        nome_display=disp_existente,
                        filial=filial_est,
                        novo_saldo=int(novo_saldo_previsto),
                        novo_codigo_royal=royal_edit
                    )
                    st.session_state["msg_estoque_atualizado"] = (
                        f"✅ Estoque atualizado! '{disp_existente}' em {filial_est}: "
                        f"{saldo_atual_est} → {int(novo_saldo_previsto)}."
                    )
                    st.session_state["manter_expander_estoque"] = True
                    st.rerun()

if "manter_expander_estoque" in st.session_state:
    del st.session_state["manter_expander_estoque"]

# --- CONSULTA DO QUE JÁ SAIU (A PARTIR DE HOJE) ---
with st.expander("📊 Consultar Saídas de Displays (A partir de hoje)"):
    saidas = carregar_saidas_json()
    if not saidas:
        st.info("Nenhuma saída real registrada a partir de hoje ainda.")
    else:
        df_saidas = pd.DataFrame(saidas)

        f1, f2 = st.columns(2)
        with f1:
            filtro_filial = st.selectbox("Filtrar por Filial:", ["Todas"] + TODAS_FILIAIS, key="filtro_saida_filial")
        with f2:
            filtro_display = st.selectbox("Filtrar por Display:", ["Todos"] + sorted(df_saidas["display"].dropna().unique().tolist()), key="filtro_saida_display")

        busca_texto = st.text_input("Buscar por Cód. Royal, Cliente ou ID do Recibo:", placeholder="Ex: 17129 ou PET MANIA", key="busca_saida_texto").strip().lower()

        df_filtrado = df_saidas.copy()
        if filtro_filial != "Todas":
            df_filtrado = df_filtrado[df_filtrado["filial"] == filtro_filial]
        if filtro_display != "Todos":
            df_filtrado = df_filtrado[df_filtrado["display"] == filtro_display]
        if busca_texto:
            mask_s = (
                df_filtrado.get("codigo_royal", pd.Series("", index=df_filtrado.index)).astype(str).str.lower().str.contains(busca_texto, na=False)
                | df_filtrado.get("nome_cliente", pd.Series("", index=df_filtrado.index)).astype(str).str.lower().str.contains(busca_texto, na=False)
                | df_filtrado.get("codigo_cliente", pd.Series("", index=df_filtrado.index)).astype(str).str.lower().str.contains(busca_texto, na=False)
                | df_filtrado.get("id_recibo", pd.Series("", index=df_filtrado.index)).astype(str).str.lower().str.contains(busca_texto, na=False)
            )
            df_filtrado = df_filtrado[mask_s]

        total_qtd_saiu = int(df_filtrado["quantidade"].sum()) if not df_filtrado.empty and "quantidade" in df_filtrado.columns else 0
        st.caption(f"Registros encontrados: **{len(df_filtrado)}**  |  Total de unidades que saíram: **{total_qtd_saiu}**")

        colunas_exibir = [c for c in ["data_hora", "id_recibo", "codigo_royal", "display", "quantidade", "filial", "codigo_cliente", "nome_cliente", "observacao"] if c in df_filtrado.columns]
        st.dataframe(df_filtrado[colunas_exibir].iloc[::-1], use_container_width=True, hide_index=True)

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

    tipo_display_selecionado = st.radio("Selecione o material a enviar:", lista_displays)
    item_sel = obter_item_display(dados_displays, tipo_display_selecionado)
    codigo_royal_sel = item_sel.get("codigo_royal", "") if item_sel else ""
    saldo_atual_filial = obter_saldo_display(dados_displays, tipo_display_selecionado, filial_selecionada)

    st.caption(f"Cód. Royal: **{codigo_royal_sel or 'Não informado'}**  |  Saldo atual em **{filial_selecionada}**: **{saldo_atual_filial}**")

    qtd_envio = st.number_input("Quantidade a enviar:", min_value=1, step=1, value=1, key="qtd_envio_display")
    if saldo_atual_filial < int(qtd_envio):
        alerta_aviso(f"⚠️ Saldo insuficiente em {filial_selecionada} (Saldo atual: {saldo_atual_filial} | Solicitado: {int(qtd_envio)}).")
    
    if tipo_display_selecionado == "DISPLAY MINI CLIENTES - FILHOTES" and not os.path.exists("display.png") and not os.path.exists("display.jpg"):
        alerta_aviso("⚠️ Imagem do display não encontrada. Suba um arquivo chamado 'display.png' no GitHub para resolver o e-mail.")
    
    observacao = st.text_input("📝 Observações para a logística (Opcional):", placeholder="Ex: Entregar apenas no período da tarde")
    
    # --- NOVAS OPÇÕES DE MODO DE ENVIO ---
    modo_envio = st.radio("Selecione o Modo de Envio:", [
        "🚀 Envio Real (Valendo)",
        "📢 Teste para a Filial (Para a filial - com aviso de IGNORAR)",
        "🔒 Teste Fechado (Só para mim - com aviso)"
    ])
    
    # --- LÓGICA DE DESTINATÁRIOS (DINÂMICA) ---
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
        
    # --- MOSTRADOR DE DESTINATÁRIOS NA TELA ---
    st.info(f"**Destinatários Principais (Para):**\n\n{', '.join(display_to)}\n\n**Em Cópia (CC):**\n\n{', '.join(display_cc) if display_cc else 'Nenhuma'}")
    
    if st.button("3. Gerar e Enviar E-mail"):
        if "EMAIL_REMETENTE" not in st.secrets or "SENHA_REMETENTE" not in st.secrets:
            alerta_erro("❌ Credenciais (Secrets) não cadastradas no Streamlit.")
        else:
            with st.spinner("Gerando recibo e disparando e-mail..."):
                
                pdf = ReciboPDF()
                
                pdf.add_page()
                agora = agora_br()
                data_hora = agora.strftime("%d/%m/%Y %H:%M")
                id_recibo = agora.strftime("%y%m%d%H%M%S") 
                pdf.criar_via('VIA CLIENTE', cliente, id_recibo, data_hora, filial_selecionada, tipo_display_selecionado, quantidade=int(qtd_envio), codigo_royal=codigo_royal_sel)
                
                pdf.add_page()
                pdf.criar_via('VIA MINASSAL', cliente, id_recibo, data_hora, filial_selecionada, tipo_display_selecionado, quantidade=int(qtd_envio), codigo_royal=codigo_royal_sel)
                
                nome_arquivo = f"Recibo_{codigo_int}.pdf"
                pdf.output(nome_arquivo)
                
                assunto = f'Envio de {tipo_display_selecionado.lower()} para o cliente "{nome_formatado_cliente} - {endereco_completo}"'
                
                is_test = modo_envio != "🚀 Envio Real (Valendo)"
                
                sucesso = enviar_email_gmail(
                    destinatarios=display_to, 
                    cc_list=display_cc, 
                    assunto=assunto, 
                    nome_cliente=nome_formatado_cliente,
                    codigo_cliente=codigo_int,
                    endereco_completo=endereco_completo,
                    caminho_pdf=nome_arquivo, 
                    tipo_display=tipo_display_selecionado,
                    quantidade=int(qtd_envio),
                    codigo_royal=codigo_royal_sel,
                    observacao=observacao, 
                    is_test=is_test
                )
                
                if sucesso:
                    if modo_envio == "🔒 Teste Fechado (Só para mim - com aviso)":
                        alerta_sucesso("✅ TESTE FECHADO: Recibo gerado e e-mail enviado APENAS para os seus e-mails (saldo não alterado).")
                    elif modo_envio == "📢 Teste para a Filial (Para a filial - com aviso de IGNORAR)":
                        alerta_sucesso(f"✅ TESTE PARA A FILIAL: E-mail enviado para ({filial_selecionada}) com o AVISO DE TESTE no assunto e corpo (saldo não alterado).")
                    else:
                        novo_saldo = baixar_saldo_display(tipo_display_selecionado, filial_selecionada, qtd=int(qtd_envio))
                        registrar_saida_json({
                            "data_hora": data_hora,
                            "id_recibo": id_recibo,
                            "codigo_royal": codigo_royal_sel,
                            "display": tipo_display_selecionado,
                            "quantidade": int(qtd_envio),
                            "filial": filial_selecionada,
                            "codigo_cliente": int(codigo_int),
                            "nome_cliente": nome_formatado_cliente,
                            "observacao": observacao.strip()
                        })
                        alerta_sucesso(f"✅ ENVIO REAL CONCLUÍDO! Saída de {int(qtd_envio)} un. registrada para ({filial_selecionada}). Novo saldo: {novo_saldo}.")
