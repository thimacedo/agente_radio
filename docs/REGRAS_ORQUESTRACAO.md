# REGRAS DE ORQUESTRAÇÃO — agente_radio

A versão histórica é preservada no Git. Consulte também [START_HERE](https://github.com/thimacedo/audio_radio/blob/main/START_HERE.md). As verificações abaixo são exemplos condicionados ao ambiente real, não comandos universais nem licença para iniciar ou encerrar processos.

## 1. Princípios (KISS, YAGNI, DRY)

**KISS (Keep It Simple, Stupid):**
- Um dispatcher por vez. Sempre.
- Um worker por vez (quando recursos limitados).
- Um subagente por tarefa. Sem fan-out desnecessário.
- Se está funcionando, não mexa.

**YAGNI (You Ain't Gonna Need It):**
- Use verificação leve de processo e do checkpoint; um nome de processo sozinho não prova vínculo, progresso ou saúde.
- Não use subagentes para tarefas simples que uma ferramenta autorizada resolve diretamente.
- Não reinicie processos automaticamente — pergunte ao orquestrador primeiro.

**DRY (Don't Repeat Yourself):**
- O dispatcher já tem estado persistido (`estado_por_arquivo/*.json`). Use-o como fonte de verdade.
- Não crie sistemas paralelos de monitoramento.
- Não repita verificações — uma verificação bem feita basta.

---

## 2. Regras Inegociáveis de Orquestração

### R1 — Processo único
**Nunca mais de 1 instância do dispatcher rodando.**
Verifique a identidade do processo por PID, comando, relação pai/filho, lease/lock e checkpoint. Se houver múltiplas instâncias, suspenda novas partidas; identifique o executor legítimo e não interrompa trabalho saudável. Encerre somente um processo específico comprovadamente órfão ou bloqueante, com autorização e procedimento seguro (preferencialmente pausa/encerramento normal). Nunca mate todos os dispatchers ou Python por nome genérico.

### R2 — Verificação de vida (heartbeat simples)
Em intervalo adequado, verificar PID vinculado, lock, atividade real e checkpoint, sem leituras repetidas de acervo. Se o executor esperado estiver ausente ou bloqueado, reportar ao orquestrador e aguardar decisão; não reiniciar automaticamente.

### R3 — Estado persistente é fonte de verdade
O estado persistido e as evidências reais prevalecem sobre logs isolados ou memória. O caminho abaixo é um exemplo histórico relativo, não um default obrigatório; usar apenas a raiz de estado validada:
```
data/processed/PRODUCAO_2026/estado_por_arquivo/*.json
```
Para verificar progresso:
```python
import json, glob
status = {}
for f in glob.glob("data/processed/PRODUCAO_2026/estado_por_arquivo/*.json"):
    d = json.load(open(f))
    s = d.get("status", "?")
    status[s] = status.get(s, 0) + 1
```

### R4 — Subagentes reportam estado a cada ação
Cada subagente DEVE:
1. Reportar o que vai fazer ANTES de fazer
2. Reportar o resultado DEPOIS de cada ação
3. Reportar erro IMEDIATAMENTE (não tentar consertar sozinho)
4. NUNCA iniciar processos em background sem confirmar com o orquestrador

### R5 — Orquestrador decide, subagente executa
- **Orquestrador:** decide quando iniciar, pausar ou reiniciar, respeitando autorização explícita e escopo.
- **Subagente:** executa exatamente o que foi pedido, nada mais
- Subagente NÃO reinicia processos sozinho
- Subagente NÃO muda configurações sozinho

### R6 — Fail-closed
Se algo falhar:
1. Parar
2. Reportar
3. Aguardar decisão
NUNCA tentar consertar automaticamente.

### R7 — Uma tarefa por subagente
- Subagente de cópia: SÓ copia
- Subagente de dispatcher: SÓ roda o dispatcher (1 vez)
- Subagente de montagem: SÓ monta
- NUNCA um subagente faz múltiplas tarefas

---

## 3. Protocolo de Resposta Constante

### Para cada processo longo, o subagente DEVE:
1. Iniciar processo longo somente se autorizado e após verificação de ambiente, slot e preflight; usar mecanismo adequado ao executor, sem assumir suporte a execução em background.
2. Reportar o PID
3. A cada 5 minutos, reportar:
   - Processo ainda está rodando? (PID existe?)
   - Quantos arquivos processados desde última verificação?
   - Algum erro novo?
4. Quando terminar, reportar resultado final

### Template de resposta do subagente:
```
[HEARTBEAT] PID: 1234 | Progresso: 45/406 (11%) | Erros: 0 | Status: rodando
[HEARTBEAT] PID: 1234 | Progresso: 67/406 (16%) | Erros: 0 | Status: rodando
[ERRO FATAL] PID: 1234 morreu. Ultimo progresso: 89/406. Aguardando instrucoes.
```

---

## 4. Verificações condicionadas ao ambiente

### Verificar executor
Use a ferramenta de inspeção disponível, sem alterar processos. Confirme PID, comando associado, processos pai/filho, lock e evidência de progresso. Uma busca por nome não comprova um executor órfão.

### Verificar progresso:
```python
import json, glob
status = {}
for f in glob.glob("data/processed/PRODUCAO_2026/estado_por_arquivo/*.json"):
    d = json.load(open(f))
    s = d.get("status", "?")
    status[s] = status.get(s, 0) + 1
print(status)
```

### Intervenção seletiva — proibido encerramento em massa
Não execute `taskkill` por nome genérico/título de janela, nem reinício indiscriminado. Se o processo estiver realmente órfão ou bloqueante, preserve checkpoint e arquivos, confirme PID/comando/vínculo, solicite autorização ao responsável e prefira o encerramento normal ou pausa; só então considere intervenção específica. Nunca interrompa deliberadamente o executor legítimo, serviços de áudio, sincronização ou sistema.

---

## 5. Lições Aprendidas (não reverter)

| Data | Problema | Causa | Solução |
|------|----------|-------|---------|
| 2026-09-05 | 10 dispatchers simultâneos | Subagentes reiniciaram sem verificar | R1 + R5 |
| 2026-09-05 | Dispatcher morreu silenciosamente | Sem heartbeat | R2 |
| 2026-09-05 | Subagente não reportou estado | Sem protocolo de resposta | R4 + Protocolo |
| 2026-09-05 | Arquivos JUL/AGO não processados | Estrutura errada (dia vs NJUD) | Verificar estrutura ANTES de rodar dispatcher |
| 2026-09-05 | OOM (Out of Memory) | Modelo Whisper `small` + 5.6GB livres | Mudar para `tiny` |
| 2026-09-05 | Thread exhaustion | Muitos workers acumulando threads | `--max-workers 1` |

---

*Registro originalmente criado em 2026-09-05; exemplos históricos de processo foram atualizados para procedimentos conservadores e portáveis.*
