# Portable handoff — revisão de retomada e reconciliação offline

Este conjunto isolado reúne ferramentas de revisão de metadados e uma suíte integrada de fixtures sintéticas. **Não é um publicador, runner de produção ou substituto da autorização do operador.** Não contém dados do Drive, áudio, transcrições, IDs reais, perfis de voz, credenciais, políticas privadas ou recibos de produção. Não inicia, encerra ou reinicia processos nem executa TTS/ASR; não consulta provedores ou planilhas e não adquire lease de execução/publicação.

## Componentes e limites

- [`resume/`](resume/README.md): verifica estrutura de checkpoint, vínculo exato entre provas e identidade, TTL, host/fila/escopo e observação de runtime. O estado `READY_FOR_REVIEW` de fixture sintética não significa que a estação real está livre. O adaptador local conservador bloqueia ocioso não comprovado; uma atividade válida retorna `ACTIVE_NO_START`. O refresh opcional copia um checkpoint validado sem ampliar sua validade ou autoridade, mediante destino e hash anterior explícitos. Nunca concede permissão de despacho.
- [`reconciler/`](reconciler/README.md): valida envelopes normalizados e uma política externa pinada, separando criação, reconciliação sem reenvio e substituição in-place com backup. Por padrão somente leitura; a gravação opcional é de estado local dedicado e exige delta exato, backup e lock. Não valida bytes de áudio nem autentica o provedor, o responsável ou a aprovação editorial por si só; não migra recibos legados automaticamente.
- [`reconciler_njud_projection/`](reconciler_njud_projection/README.md): extensão opcional e isolada do reconciliador, para envelopes normalizados de NJUD com layout explícito D/E, identidade de aba/linha/data/edição e fonte vinculadas por prova independente. O pacote original continua intacto. Não é adaptação de registros legados: quando faltam lease real, tempos e demais provas autênticas, HOLD sem nova contagem; uma entrega histórica verificada permanece registrada no sistema original. Nenhuma consulta, autenticação remota, publicação, atualização de planilha ou despacho automático é implementada.
- [`tests_e2e/`](tests_e2e/README.md): integra os CLIs reais em cópias temporárias com metadados fictícios, sem rede/credenciais nem execução de produção. A simulação de bloqueio ou 429 prova somente rejeição de evidência e ausência de contagem indevida; não certifica retry/backoff de um publicador real.

Consulte também o [README operacional](../../README.md), as [regras de agentes](../../AGENTS.md), o [guia de retomada](https://github.com/thimacedo/audio_radio/blob/main/START_HERE.md) e os [guards metadata-only de boletins](../portable_guards/README.md). O guard de boletins não se aplica automaticamente a NJUD, GIRO ou substituição same-ID.

## Executar somente com fixtures

Pré-requisito: Python 3.11+ com biblioteca padrão, em checkout isolado e ambiente autorizado; não requer instalar dependências nem obter credenciais. A suíte deve ser executada a partir desta pasta:

```powershell
Push-Location resume
python -B -m unittest -q test_resume
Pop-Location
Push-Location reconciler
python -B verify_offline.py
Pop-Location
python -B -m unittest discover -s tests_e2e -p "test_*.py" -v
```

Para testar a extensão opcional, execute `python -B verify_offline.py` a partir de `reconciler_njud_projection/`. Os testes E2E acima continuam a testar o pacote original. Teste apenas fixtures sintéticas, não registros históricos ou estado real.

Para testar a CLI do reconciliador manualmente, siga seu README e gere uma pasta de demonstração nova (`make_example.py demo --all-modes`). Todos os IDs e hashes de exemplo são fictícios; não os envie a conectores. A CLI do resume exige config, checkpoint e observação com caminhos absolutos autorizados e dentro do workspace; use somente uma árvore de testes temporária, com fixtures descritas no README. As opções `check` e `refresh` não autenticam entradas; não aponte exemplos ou políticas sintéticas para uma estação real. Não utilize `--save-state` em um estado de produção durante testes.

## Antes de uso real

Um adaptador autorizado e independente deve obter, autenticar e vincular as provas atuais de fonte, alvo, versão, gate, backup, escopo, lease e readback, e construir explicitamente o envelope e política privados. Nenhuma ferramenta deste pacote executa esse adaptador, publica, edita planilhas ou representa aprovação. Valide ambiente e disponibilidade real, preserve o executor saudável e mantenha WIP pesado e escritor remoto únicos. Em conflito, prova ausente, quota ou indisponibilidade, HOLD e informe o responsável. Não invente metadados, nem eleve o estado sintético a fato de produção. A validação de fixtures satisfaz o contrato offline, não certifica automaticamente um novo ambiente, a adaptação de recibos históricos ou a reprodução completa de uma estação.

