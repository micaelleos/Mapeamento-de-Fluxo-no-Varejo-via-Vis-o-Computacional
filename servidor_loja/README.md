# Servidor da loja

Lê os vídeos das câmeras, roda o detector de pessoas (YOLO ou o simulado) e publica as detecções por
MQTT. Projeção na planta, fusão e rastreamento acontecem no **backend**.

Contrato das mensagens: [`specs/001-backend-ingestao-loja/contracts/mqtt.md`](../specs/001-backend-ingestao-loja/contracts/mqtt.md).

| Tópico (`varejo/{loja}/…`) | O que é |
|---|---|
| `cena` | retida; resolução e um JPEG de cada câmera, no início de cada sessão |
| `deteccoes` | um instante: pés de todas as câmeras, em pixels |
| `status` | a cada 5 s, também pausado: estado, fps, latência, câmeras, CPU/RAM/GPU |
| `conexao` | `online`/`offline` retido (Last Will: o broker avisa se o processo cair) |
| `comando` | assinado: `ligada=false` pausa, `ligada=true` abre uma sessão nova |

## Rodar localmente (sem GPU)

```bash
pip install -e ".[dev]"
python -m varejo_cv.sintetico dados/cena_sintetica --duracao 60   # cena de demonstração
amqtt &                                                             # broker local
varejo-loja --config servidor_loja/config_exemplo.yaml
```

## Com Docker

```bash
docker build -f servidor_loja/Dockerfile -t varejo-loja .                    # com YOLO (grande)
docker build -f servidor_loja/Dockerfile --build-arg EXTRAS= -t varejo-loja . # só detector simulado
docker run --rm -v $PWD/dados:/dados -e MQTT_HOST=... varejo-loja
```

## Com o EMQX e YOLO

No `config_exemplo.yaml`, troque o bloco `detector` pelo de YOLO e defina:
`MQTT_HOST`, `MQTT_PORTA=8883`, `MQTT_TLS=true`, `MQTT_USUARIO` e `MQTT_SENHA` (usuário da loja).

## No Google Colab (GPU)

O notebook [`colab.ipynb`](colab.ipynb) lê os vídeos do Google Drive, roda o YOLO na GPU e publica no
EMQX.

1. Abra o notebook no Colab: *Arquivo → Abrir notebook → GitHub*, colando a URL do repositório, ou
   faça upload do arquivo. Escolha o ambiente de execução **GPU (T4)**.
2. No painel 🔑 (*Secrets*), crie os segredos e ative o acesso do notebook:

   | Segredo | Valor |
   |---|---|
   | `MQTT_HOST` | endereço do deployment EMQX |
   | `MQTT_USUARIO` / `MQTT_SENHA` | o usuário **da loja** no EMQX |
   | `MQTT_PORTA` | opcional, padrão `8883` |
   | `HF_TOKEN` | opcional: só para baixar a `scene_071` pelo notebook |

3. No Drive, os vídeos ficam numa pasta com uma subpasta por câmera:

   ```
   MyDrive/varejo/videos/
   ├── camera_0644/video.mp4
   ├── camera_0645/video.mp4
   └── ...                    (ou camera_0644.mp4 direto na pasta)
   ```

4. *Ambiente de execução → Executar tudo*. A última célula fica rodando. Para parar, interrompa a
   célula; a loja publica `offline`. Pausar e retomar também funciona pelo site.

O notebook clona o ramo `main` do GitHub; mude o parâmetro `RAMO` para testar outro ramo. As senhas
nunca aparecem no notebook: o YAML gerado em `/content/loja.yaml` só contém `${VAR}`.
