"""Gera dados FICTÍCIOS para testar o fluxo e o dashboard.

Rodar (depois de `python -m backend.criar_banco`):
    python -m banco.gerar_dados            # 100 usuários e 500 solicitações
    python -m banco.gerar_dados --limpar   # apaga as solicitações antes de gerar

Cada solicitação percorre só transições válidas de backend/estados.py, e todo passo
fica no histórico — assim os indicadores de decisões e de tempo saem do histórico real.
"""
import argparse
import random
from datetime import datetime, timedelta

from sqlalchemy import delete, func, select

from backend.criar_banco import criar
from backend.db import SessionLocal
from backend.estados import Estado, validar_transicao
from backend.modelos import HistoricoEstado, Solicitacao, Usuario
from backend.schemas import DicionarioResposta, Fonte, Revisao, Verificacao

SEMENTE = 42
INICIO = datetime(2026, 7, 1)
FIM = datetime(2026, 12, 9)

NOMES = ["Ana", "Carlos", "Juliana", "Pedro", "Beatriz", "Rafael", "Fernanda", "Lucas", "Mariana",
         "Gustavo", "Camila", "Thiago", "Larissa", "Bruno", "Patrícia", "Diego", "Aline", "Rodrigo",
         "Vanessa", "Marcelo"]
SOBRENOMES = ["Silva", "Souza", "Oliveira", "Santos", "Lima", "Costa", "Ribeiro", "Almeida",
              "Pereira", "Carvalho", "Gomes", "Martins", "Rocha", "Araújo", "Barbosa"]

# peso de cada serviço e exemplos de pedido
SERVICOS = {
    "SEP01": (0.20, ["Minha formação atende aos requisitos do cargo?",
                     "Posso solicitar isenção da taxa de inscrição?",
                     "Conferir se minha experiência conta para a prova de títulos."]),
    "SEP02": (0.14, ["Conferir minha documentação para a posse.",
                     "Quais documentos ainda faltam para minha posse?"]),
    "SEP03": (0.07, ["Qual é a tabela de subsídio da minha carreira?"]),
    "SEP04": (0.08, ["Não consigo acessar meu holerite.",
                     "Como interpretar um desconto no meu demonstrativo?"]),
    "SEP05": (0.06, ["Como obter minha Cédula C para o imposto de renda?"]),
    "SEP06": (0.12, ["Meus certificados servem para progressão horizontal?",
                     "Conferir documentos do meu pedido de progressão."]),
    "SEP07": (0.12, ["Quais documentos preciso para licença por doença em pessoa da família?",
                     "Como agendar minha licença-prêmio?"]),
    "SEP08": (0.06, ["Como consultar minha margem consignável?"]),
    "SEP09": (0.10, ["Analisar meu requerimento de atualização cadastral.",
                     "Preciso atualizar meu endereço e dependentes."]),
    "SEP10": (0.05, ["Qual a situação do meu requerimento administrativo?"]),
}
CONCURSOS = ["CON001", "CON002", "CON003"]

# destino final de cada solicitação (pesos) e o caminho de estados até ele
CAMINHOS = {
    "respondida_direto": (0.52, ["em_processamento", "aguardando_revisao", "aprovada", "respondida"]),
    "respondida_apos_correcao": (0.08, ["em_processamento", "aguardando_revisao", "em_correcao",
                                        "em_processamento", "aguardando_revisao", "aprovada", "respondida"]),
    "respondida_apos_complementacao": (0.05, ["em_processamento", "aguardando_complementacao",
                                              "em_processamento", "aguardando_revisao", "aprovada",
                                              "respondida"]),
    "aguardando_complementacao": (0.11, ["em_processamento", "aguardando_complementacao"]),
    "complementacao_pedida_pelo_analista": (0.04, ["em_processamento", "aguardando_revisao",
                                                   "aguardando_complementacao"]),
    "aguardando_revisao": (0.11, ["em_processamento", "aguardando_revisao"]),
    "reprovada": (0.05, ["em_processamento", "aguardando_revisao", "reprovada"]),
    "em_processamento": (0.03, ["em_processamento"]),
    "erro": (0.01, ["em_processamento", "erro_processamento"]),
}

JUSTIFICATIVAS = {
    "reprovar": "A minuta citou versão desatualizada do edital.",
    "solicitar_correcao": "A formação foi extraída incorretamente do diploma.",
    "solicitar_complementacao": "O documento enviado está ilegível.",
}
DECISAO_DO_ESTADO = {"aprovada": "aprovar", "reprovada": "reprovar",
                     "em_correcao": "solicitar_correcao"}


def _sortear(dic: dict) -> str:
    chaves = list(dic)
    return random.choices(chaves, weights=[dic[c][0] for c in chaves])[0]


def _data_criacao() -> datetime:
    """Demanda crescente ao longo do semestre (mais pedidos nos meses finais)."""
    dias = (FIM - INICIO).days
    return INICIO + timedelta(days=int(dias * random.random() ** 0.7),
                              hours=random.randint(7, 18), minutes=random.randint(0, 59))


def _dicionario(protocolo: str, categoria: str) -> dict:
    return DicionarioResposta(
        protocolo=protocolo, categoria=categoria,
        dados_extraidos={"exemplo": "dados fictícios"},
        verificacoes=[Verificacao(descricao="Documento legível", resultado="ok")],
        fontes=[Fonte(documento_id="DOC-DEMO", titulo="Documento demonstrativo", pagina=1)],
        minuta_resposta="Resposta demonstrativa gerada para testes.",
    ).model_dump(mode="json")


def gerar(qtd_usuarios: int = 100, qtd_solicitacoes: int = 500, limpar: bool = False) -> None:
    random.seed(SEMENTE)
    criar()
    with SessionLocal() as s:
        if limpar:
            s.execute(delete(HistoricoEstado))
            s.execute(delete(Solicitacao))
            s.commit()

        # ---------- usuários ----------
        existentes = s.scalar(select(func.count()).select_from(Usuario))
        novos = []
        for i in range(existentes, qtd_usuarios):
            nome = f"{random.choice(NOMES)} {random.choice(SOBRENOMES)}"
            perfil = "ANALISTA" if i % 33 == 0 else "GESTOR" if i % 50 == 1 else "CIDADAO"
            novos.append(Usuario(nome=nome, email=f"usuario{i + 1:03d}@exemplo.com", perfil=perfil))
        s.add_all(novos)
        s.commit()
        cidadaos = s.scalars(select(Usuario.id).where(Usuario.perfil == "CIDADAO")).all()
        analistas = s.scalars(select(Usuario.id).where(Usuario.perfil == "ANALISTA")).all()

        # ---------- solicitações ----------
        criacoes = sorted(_data_criacao() for _ in range(qtd_solicitacoes))
        contador_ano: dict[int, int] = {}
        for criado in criacoes:
            ano = criado.year
            if ano not in contador_ano:  # continua do maior protocolo já existente (não repete)
                ultimo = s.scalar(select(func.max(Solicitacao.protocolo))
                                  .where(Solicitacao.protocolo.like(f"SEP-{ano}-%")))
                contador_ano[ano] = int(ultimo.rsplit("-", 1)[1]) if ultimo else 0
            contador_ano[ano] += 1
            protocolo = f"SEP-{ano}-{contador_ano[ano]:04d}"
            categoria = _sortear(SERVICOS)
            sol = Solicitacao(protocolo=protocolo, solicitante_id=random.choice(cidadaos),
                              categoria=categoria,
                              concurso=random.choice(CONCURSOS) if categoria == "SEP01" else None,
                              descricao=random.choice(SERVICOS[categoria][1]),
                              situacao=Estado.RECEBIDA.value, criado_em=criado, atualizado_em=criado)
            s.add(sol)
            s.flush()

            momento = criado
            atual = Estado.RECEBIDA
            caminho = CAMINHOS[_sortear(CAMINHOS)][1]
            analista = random.choice(analistas)
            for passo in caminho:
                novo = Estado(passo)
                validar_transicao(atual, novo)  # garante que só gera transições válidas
                # tempos: processamento em minutos; revisão humana em horas/dias
                if novo == Estado.AGUARDANDO_REVISAO or novo == Estado.EM_PROCESSAMENTO:
                    momento += timedelta(minutes=random.randint(2, 40))
                elif novo == Estado.RESPONDIDA:
                    momento += timedelta(minutes=1)
                else:
                    momento += timedelta(hours=random.uniform(2, 72))
                if novo == Estado.EM_PROCESSAMENTO and atual == Estado.AGUARDANDO_COMPLEMENTACAO:
                    momento += timedelta(days=random.uniform(1, 6))  # cidadão demora a complementar
                if momento > FIM + timedelta(days=1):
                    break

                decisao = DECISAO_DO_ESTADO.get(novo.value)
                if novo == Estado.AGUARDANDO_COMPLEMENTACAO and atual == Estado.AGUARDANDO_REVISAO:
                    decisao = "solicitar_complementacao"
                justificativa = JUSTIFICATIVAS.get(decisao) if decisao else None
                humano = decisao is not None or novo == Estado.RESPONDIDA

                if novo == Estado.AGUARDANDO_REVISAO and sol.dicionario is None:
                    sol.dicionario = _dicionario(protocolo, categoria)
                if novo == Estado.APROVADA:
                    dic = DicionarioResposta(**sol.dicionario)
                    dic.revisao = Revisao(decisao="aprovar", responsavel_id=analista, data=momento,
                                          versao_aprovada=dic.versao)
                    sol.dicionario = dic.model_dump(mode="json")
                    sol.resposta_publica = dic.minuta_resposta

                s.add(HistoricoEstado(solicitacao_id=sol.id, estado_anterior=atual.value,
                                      estado_novo=novo.value, responsavel_id=analista if humano else None,
                                      decisao=decisao, justificativa=justificativa, data=momento))
                atual = novo
            sol.situacao = atual.value
            sol.atualizado_em = momento
        s.commit()
        total = s.scalar(select(func.count()).select_from(Solicitacao))
    print(f"Dados fictícios gerados: {total} solicitações.")


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--usuarios", type=int, default=100)
    p.add_argument("--solicitacoes", type=int, default=500)
    p.add_argument("--limpar", action="store_true")
    a = p.parse_args()
    gerar(a.usuarios, a.solicitacoes, a.limpar)
