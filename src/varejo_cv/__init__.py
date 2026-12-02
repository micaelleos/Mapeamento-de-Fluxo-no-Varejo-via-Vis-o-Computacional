"""varejo_cv: mapeamento de fluxo e permanência de clientes no varejo físico com visão computacional.

Pipeline: câmeras/NVR → detecção (YOLO) → projeção homográfica na planta → fusão multicâmera →
rastreamento no plano → métricas (mapa de calor, permanência, KPIs por zona).
"""

__version__ = "0.1.0"
