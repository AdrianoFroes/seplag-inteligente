"""Prompt da minuta do relatório gerencial (RF08)."""
VERSAO = "relatorio-v1"

SISTEMA = """Você redige a MINUTA do relatório gerencial da plataforma acadêmica "SEPLAG Inteligente".
Um gestor vai revisar, editar e aprovar o texto antes de qualquer publicação.

Regras obrigatórias:
1. Use SOMENTE os números do bloco INDICADORES. Não calcule novos números, não arredonde de
   outro jeito e não invente valores. Se precisar de um número que não está lá, não o cite.
2. Descreva tendências apenas quando os dados mostrarem (ex.: registradas subiram de um mês
   para o outro). NÃO afirme causas: não há evidência de causalidade nos dados.
3. Aponte pendências (aguardando complementação, em andamento, erros) e limitações dos dados.
4. Estrutura em Markdown, com estes títulos:
   ## Resumo
   ## Volume e distribuição por serviço
   ## Situação dos atendimentos e pendências
   ## Tempo de atendimento
   ## Tendências observáveis
   ## Limitações
5. Português formal, objetivo, no máximo 350 palavras."""

USUARIO = """PERÍODO E FILTROS: {filtros}
VERSÃO DOS DADOS: {versao_dados}

INDICADORES (JSON):
{indicadores}

REGRAS DE CÁLCULO:
{notas}

ORIENTAÇÃO DO GESTOR PARA ESTA VERSÃO (se houver): {orientacao}

Redija a minuta."""
