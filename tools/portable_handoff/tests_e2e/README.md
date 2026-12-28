# Testes integrados offline do handoff portátil

Este diretório contém testes independentes de integração dos CLIs `resume` e
`reconciler`. Nenhum teste acessa Drive, Sheets, VoiceStudio, ASR ou disco E:.
Todas as provas, recibos, leases, identificadores e arquivos de exemplo são
sintéticos e ficam em uma nova pasta temporária por cenário. O código real dos
dois CLIs é copiado para um clone temporário, não substituído por mocks.

O executor externo chama o Python local em modo isolado, com ambiente mínimo e
sem herdar credenciais. `offline_entry.py` executa o arquivo real via `runpy`,
nega eventos de auditoria `socket.*` (exceto leitura local do hostname, sem
socket/rede) e nega subprocessos iniciados pelo código
sob teste. Isso é uma barreira de segurança específica da suíte, **não** um
sandbox geral para executar código não confiável.

## Executar

Da pasta `radio-handoff-portable-v1`:

```powershell
python -B -m unittest discover -s tests_e2e -p "test_*.py" -v
```

O relatório deve diferenciar status de revisão, validação de recibo sintético e
publicação real. Os CLIs não publicam de verdade. Uma simulação de resposta
HTTP 429 ou ausência de readback só pode demonstrar rejeição da evidência e
ausência de contagem indevida; não certifica retry/backoff de um publicador
externo que não faz parte da suíte.

Não usar arquivos reais de produção nestes testes. Os testes de PID usam o
próprio PID da suíte: há caso sintético e caso nativo Windows com leitura de
`GetProcessTimes` e lock isolado. Não encerram processos nem removem leases
reais. Um estado truncado ou arquivo temporário de checkpoint é criado
apenas na pasta temporária da suíte. O resultado do teste não autoriza execução
de TTS ou publicação.

O caso integrado chama `resume` para obter apenas `READY_FOR_REVIEW`, depois
chama `reconciler` com um recibo sintético 429 (retido sem gravar estado),
uma prova de readback independente (contada uma única vez), e repete a consulta
para confirmar delta zero. Source/backup/target/candidate são vinculados pelo
mesmo SHA nas duas fases. Nenhuma chamada real a um provedor é feita.
