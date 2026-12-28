# agente_radio — orientação para agentes de qualquer ambiente

Leia primeiro [AGENTS.md](../AGENTS.md), [README.md](../README.md), [regras de orquestração](REGRAS_ORQUESTRACAO.md) e [START_HERE](https://github.com/thimacedo/audio_radio/blob/main/START_HERE.md). A arquitetura de agente pode usar ferramentas, conectores ou skills disponíveis e autorizados no ambiente escolhido; nenhuma ferramenta proprietária é pré-requisito universal.

O fluxo histórico usava a skill `ai-agent-orchestrator` através de `skill_view` em um ambiente específico. Essa integração não está garantida na estação ou em outra IA; não a trate como obrigatória e não instale a skill, Hermes ou qualquer componente para contornar uma limitação. Se disponível e autorizada, use-a como referência complementar. As instruções versionadas e a evidência atual prevalecem.

## Ciclo genérico de execução

1. **Percepção:** inspecionar estado real, versão, ambiente, item, fontes, locks e autorizações. Ausência de acesso não equivale a ausência de arquivo.
2. **Planejamento:** decompor em preparação, execução, gate, entrega e readback; tarefas disjuntas, um executor pesado e um escritor remoto. Usar apenas procedimentos disponíveis e comprovados.
3. **Execução:** validar pré-requisitos e dry-run/testes isolados antes de iniciar qualquer processo ou escrita. Preservar originais, versões e evidências; não repetir síntese ou upload sem necessidade demonstrada.
4. **Adaptação:** verificar resultado e diferença em relação ao estado anterior, registrar falha/retensão e solicitar a decisão que falta. Provas de aprovação e publicação não podem ser substituídas por memória, atividade intermediária ou inferência.

## Convenções

- Coordenação explícita em vez de paralelismo indiscriminado; preservar processos saudáveis e utilizar memória apenas como contexto auxiliar.
- Nenhum encerramento em massa, por nome genérico de executável, ou reinício automático. Confirmar PID/comando, vínculo, estado de trabalho e autorização antes de uma intervenção seletiva; preferir pausa ou encerramento normal com checkpoint.
- Reportar resultados objetivos por atribuição, sem dupla contagem de entregas. Ao faltar ferramenta ou acesso necessários, registrar a limitação e reter o item, em vez de inventar um comando ou presumir privilégio.
- Documentos históricos ausentes da branch padrão não são autoridade recuperada; leia as regras versionadas presentes e recorra ao responsável quando houver conflito.
