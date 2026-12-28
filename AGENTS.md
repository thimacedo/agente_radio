# Instruções para agentes — agente_radio

Este repositório contém o pipeline operacional da Rádio Justiça Potiguar. Antes de executar qualquer mudança, leia [docs/AGENTS.md](docs/AGENTS.md), [docs/REGRAS_ORQUESTRACAO.md](docs/REGRAS_ORQUESTRACAO.md) e o [README.md](README.md). Consulte também a documentação editorial em [audio_radio](https://github.com/thimacedo/audio_radio), especialmente [START_HERE](https://github.com/thimacedo/audio_radio/blob/main/START_HERE.md). Não presuma ferramentas proprietárias, skills ou checkout local disponíveis; use o ciclo genérico descrito nas regras.

## Regras de segurança e continuidade

- Inspecione `git status --short`, branch e remoto antes de editar; preserve todas as mudanças locais e arquivos não versionados. Não use `reset --hard`, `clean -fd` ou force push.
- Não assuma que documentos citados no README estejam presentes: `DECISOES.md` e `PROCEDIMENTO_PADRAO.md` não foram encontrados na branch padrão na revisão de 13/12/2026. Procure no checkout local e no histórico; não recrie regras oficiais por suposição.
- Preserve arquivos originais, locuções aprovadas, sequenciamento, atribuições de vozes e bloqueios editoriais. Não substitua entregas existentes sem validação e autorização apropriadas.
- O estado persistido do pipeline e os arquivos reais têm prioridade sobre relatos de sessão e memória auxiliar. Honcho não autoriza edição, exclusão ou publicação.
- Codex e Antigravity devem trabalhar em tarefas distintas. Para código, use branches/worktrees isoladas quando disponíveis; para mídia compartilhada, use bloqueio por item e uma fila única verificada.
- Antes de usar VoiceStudio, verifique os WAVs já existentes e sua integridade. Não sintetize novamente sem necessidade comprovada.
- Não publique tokens, chaves, arquivos privados ou dados de produção sensíveis. Não execute sincronização destrutiva com o Drive.
- Nunca encerre processos em massa por nome de executável ou título de janela; confirme PID, comando, vínculo e estado, e obtenha autorização para intervenção seletiva. Preserve o executor saudável.
- Execute testes em pastas isoladas e registre resultados verificáveis. Falha de teste ou ausência de arquivo não equivale a sucesso.
- Se houver conflito entre documentação e comportamento atual, pare a alteração de risco e registre a divergência para decisão do operador.

## Limites deste repositório

Este repositório é o **pipeline de execução**. O repositório [audio_radio](https://github.com/thimacedo/audio_radio) é a referência para documentação editorial e registros de produção. Não mantenha duas versões independentes da mesma regra.
