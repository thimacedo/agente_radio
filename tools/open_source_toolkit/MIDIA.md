# Mídia e edição
## Lua no DaVinci Resolve
A API oficial é a documentação de scripting da versão instalada; a [página oficial do Resolve Studio](https://www.blackmagicdesign.com/products/davinciresolve/studio) descreve suporte a scripting. O [repositório Lua](https://github.com/lua/lua) é um espelho de desenvolvimento, mantido com atualização irregular. Releases estáveis e licença: [lua.org/download](https://www.lua.org/download.html), [licença](https://www.lua.org/license.html) (MIT).

**Adoção:** executar o preflight somente leitura na console Lua do Resolve, antes de tocar uma timeline ou enviar render. O script não usa io/os, não chama SetSetting, AddMarker, SaveProject nem render. As APIs e a versão real do Resolve devem ser confirmadas na documentação instalada. A meta 29,97 FPS é específica de um fluxo TV; outros projetos podem ter outra meta. Um projeto diferente não deve ser alterado só para satisfazer o preflight.

Script [resolve_preflight.lua](media/resolve_preflight.lua) e [fixture](media/test_resolve_preflight.lua) aprovados em 18/18 casos simulados no Lua 5.4 existente na nuvem. O programa não foi executado no Resolve real. Em ambiente independente com Lua já disponível, o fixture pode ser executado com `lua test_resolve_preflight.lua resolve_preflight.lua`; nenhum runtime novo é obrigatório.

**Uso seguro na ilha ou em casa:**
1. Verifique que o projeto e a timeline em tela são os pretendidos.
2. Abra a console Lua (Workspace > Console, se disponível), confira as APIs da versão e rode o preflight.
3. Compare FPS da timeline, FPS de referência do projeto, faixas, timecode e frames brutos. FPS ausente não é aprovação. Não conclua duração em segundos sem compreender a base de frames/timecode.
4. Se houver divergência, interrompa a operação solicitada e verifique a necessidade de uma timeline/projeto separado. Não mudar FPS, clipes ou projeto automaticamente.
5. Só executar testes com mocks em runtime isolado; Lua standalone não substitui a ponte nem o motor do Resolve.

## Bandit-v2
O [upstream](https://github.com/kwatcharasupat/bandit-v2) implementa separação de diálogo, música e efeitos em áudio audiovisual. Código Apache 2.0; licença e proveniência dos pesos precisam ser verificadas separadamente. Referências: [inference.py](https://github.com/kwatcharasupat/bandit-v2/blob/main/inference.py), [requirements.in](https://github.com/kwatcharasupat/bandit-v2/blob/main/requirements.in), [inference.yaml](https://github.com/kwatcharasupat/bandit-v2/blob/main/expt/inference.yaml), [paper](https://arxiv.org/abs/2407.07275).

**Status: piloto bloqueado em estações sem CUDA.** A implementação upstream move modelo e tensores para CUDA e usa PyTorch com CUDA; não é substituto direto para FFmpeg, edição no Resolve ou VoiceStudio. A configuração usa 48 kHz e o exemplo de desempenho não comprova funcionamento no i5/UHD630. Não instalar drivers, Torch nem baixar pesos automaticamente; não mudar o ambiente do pipeline de rádio. Não baixar músicas de terceiros.

### Protocolo de um futuro piloto, em estação separada
- Confirmar GPU NVIDIA/CUDA, compatibilidade de pacotes, espaço, licença comercial dos pesos, versão/hash oficial e custo antes do download (upstream usa torch.load; checkpoint não confiável pode executar código). Usar ambiente isolado, sem credenciais ou rede de produção.
- Selecionar 15–30 segundos de entrevista/sonora fornecida e autorizada, de preferência material difícil (diálogo com ambiente). Copiar para scratch, preservar o original, registrar hash e parâmetros. Usar input de 48 kHz e validar taxa/duração do output (o código upstream pode guardar a taxa de entrada após resample). 
- Comparar original e stems com escuta e métricas apropriadas: inteligibilidade, conteúdo, presença de cortes/artefatos, alinhamento, clipping, vazamento entre stems. Não inferir palavras ausentes nem reconstruir música protegida. Se a qualidade não melhorar, manter versão original e usar as ferramentas existentes.
- Não usar stems como master final sem gate técnico/editorial, não publicar nem sobrescrever. Só promover procedimento após teste e documentação em estação compatível. A rádio mantém prioridade e exclusividade do executor pesado.

Nenhuma instalação, download de modelo, edição no Resolve ou processamento de mídia é efetuado por este kit.
