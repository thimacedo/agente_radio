# agente_radio — Pipeline operacional de produção de rádio

Este repositório contém o código operacional. O repositório [audio_radio](https://github.com/thimacedo/audio_radio) contém a documentação editorial, os registros agregados e o [guia de retomada para uma nova IA](https://github.com/thimacedo/audio_radio/blob/main/START_HERE.md). Uma cópia do código não reproduz, por si só, o ambiente, as autorizações, os assets, os perfis de voz, as fontes, os manifestos privados ou o estado corrente de uma estação.

## Antes de qualquer execução

1. Leia [AGENTS.md](AGENTS.md), [docs/AGENTS.md](docs/AGENTS.md), [regras de orquestração](docs/REGRAS_ORQUESTRACAO.md) e o guia de retomada. Confirme branch, versão e alterações locais com verificação não destrutiva; preserve o checkout existente, dados originais e versões aprovadas. Não faça reset, atualização em massa ou sincronização automática.
2. Use apenas uma estação/checkout autorizados e saudáveis, com staging isolado. Não assuma letras de unidade, caminhos absolutos, perfil de voz, clones ou credenciais de outra máquina. O acesso aos serviços e à fonte deve ser confirmado separadamente. Não acesse um volume sob alerta de integridade.
3. Mantenha um executor pesado e um escritor remoto por vez. Recupere o manifesto e recibos vigentes, valide item, fonte, autorização, integridade, vozes e destino. Faça testes/dry-run isolados antes de invocar produção; não inicie serviços ou processo pesado só porque um comando existe.

## Entradas versionadas verificadas

| Arquivo | Função e limite |
|---|---|
| [`dev.ps1`](dev.ps1) | Wrapper Windows/PowerShell para `ambiente`, `check`, `test`, `setup`, `backend`, `pipeline`; usa Python 3.11 do ambiente virtual do projeto. |
| [`scripts_pipeline/shared/ambiente.py`](scripts_pipeline/shared/ambiente.py) | Diagnóstico do ambiente e descoberta do acervo; não monta volumes ou autoriza publicação. |
| [`docs/DRIVE_AUTOMATICO.md`](docs/DRIVE_AUTOMATICO.md) | Regras de descoberta dinâmica do Drive e tratamento de indisponibilidade/ambiguidade. |
| [`scripts_pipeline/njud/controle_producao.py`](scripts_pipeline/njud/controle_producao.py) | Preparação e validação do manifesto de peças de NJUD. |
| [`scripts_pipeline/montagem_jornais.py`](scripts_pipeline/montagem_jornais.py) | Montagem canônica de candidato de NJUD a partir de manifesto aceito; não autoriza publicação nem escuta/conteúdo. |
| [`docs/PRODUCAO.md`](docs/PRODUCAO.md) | Guia de produção, sujeito à conferência de versão e entradas reais. |

O wrapper documenta Python 3.11, as dependências em [`requirements-dev.txt`](requirements-dev.txt), FFmpeg e ffprobe no PATH. O comando `setup` cria/instala dependências e não é uma etapa de diagnóstico: só use quando necessário, em ambiente autorizado. `backend` e `pipeline` podem iniciar processamento; não os invoque automaticamente. Para diagnóstico somente leitura, se o ambiente virtual já estiver disponível e o checkout validado, execute:

```powershell
./dev.ps1 ambiente
./dev.ps1 ambiente --obrigatorio
```

O wrapper invoca `python -m shared.ambiente --json` com o interpretador e `PYTHONPATH` configurados para o checkout; `--obrigatorio` falha quando o acervo não é validado. Ao executar diretamente o módulo, é necessário configurar o mesmo interpretador e import path. O diagnóstico não é autorização de escrita. Para checar dependências ou executar testes em staging isolado, use `./dev.ps1 check` e `./dev.ps1 test` somente após confirmar pré-requisitos e escopo.

## Montagem NJUD — contrato atual

O montador canônico requer `manifesto_producao.json` válido, preparado por `njud.controle_producao`, com política aceita, edição/data explícitas, versão, quatro pares únicos cabeça/corpo em ordem editorial e checksums íntegros. As peças devem estar dentro do lote autorizado; o número da edição deve corresponder à pasta. O limite padrão do manifesto é 300s; valores superiores, até 900s, exigem autorização humana explícita vinculada. O resultado é um candidato versionado, sem sobrescrever versões ou aprovar conteúdo automaticamente. Helpers legados de separação e argumentos de CLI não tornam brutos ou cortes sem manifesto entradas aceitas pelo montador canônico.

A CLI possui os argumentos posicionais `pasta_entrada`, `pasta_saida` e o filtro `--njud`, além de opções técnicas descritas na ajuda. Use caminhos explícitos de entrada preparada e saída isolada, filtro de edição e o manifesto validado; nunca execute sem filtro ou com defaults em um acervo real por suposição. Para consultar a interface, no checkout saudável e após diagnóstico, o wrapper documenta:

```powershell
./dev.ps1 pipeline scripts_pipeline/montagem_jornais.py --help
```

O wrapper pode preparar um diretório temporário; não é um teste do VoiceStudio, das fontes, da integridade editorial ou das permissões de entrega. Para qualquer candidato real, separar preparação, processamento, gate independente, readback remoto e reconciliação em planilha. Não sincronizar ou publicar por mera conclusão técnica.

## Referências históricas e entradas **não confirmadas**

As versões antigas deste README descreviam árvore `src/`, comandos de dispatcher, monitor, ciclo e sincronização. A revisão da branch padrão não encontrou `src/iniciar_ciclo.py`, `src/sync/drive.py`, `src/orchestration/safe_runner.py`, `src/plan/generator.py`, `src/sync/copy.py`, `src/pipeline/dispatcher.py`, `src/pipeline/monitor.py` nem `teste_ciclo.py` no local citado. Não execute esses comandos nem tente recriar o fluxo por suposição. Os arquivos `DECISOES.md`, `PROCEDIMENTO_PADRAO.md` e `CHANGELOG.md` citados em versões históricas também não foram localizados na branch padrão. Verifique o checkout autorizado ou o histórico para investigação somente leitura; os registros antigos permanecem no histórico Git.

Scripts antigos podem ser shims, placeholders ou ter sido substituídos. A existência de um nome de arquivo não comprova que seja um runner funcional. Os utilitários auxiliares locais utilizados na produção podem não estar versionados; não transfira configurações reais, credenciais, fontes, perfis de voz, logs, comprovantes ou identificadores privados para o Git. Caso as entradas ou provas necessárias não estejam disponíveis, o estado é HOLD.

Para mais contexto, consulte a [documentação editorial e operacional](https://github.com/thimacedo/audio_radio) e o [histórico da migração de nome](docs/RENOMEACAO_AGENTE_RADIO.md). Não mantenha duas versões independentes das regras de publicação.

## Toolkit opcional para pesquisa, mídia e referências

O [kit portátil de fontes públicas e mídia](tools/open_source_toolkit/README.md) inclui consultas pontuais à BrasilAPI, referências Markdowner, preflight Lua somente leitura e verificação ABNT; é independente do pipeline e não instala componentes na estação. Utilize apenas sob demanda, com dados autorizados e sem bloquear a produção. A documentação informa restrições e testes isolados; não habilita edição/publicação.
