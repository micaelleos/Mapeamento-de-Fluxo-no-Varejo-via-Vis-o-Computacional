import ast
import json
import re
from pathlib import Path

NB = Path(__file__).parent.parent / "servidor_loja" / "colab.ipynb"


def _celulas():
    nb = json.loads(NB.read_text(encoding="utf-8"))
    assert nb["nbformat"] == 4
    return [(c["cell_type"], "".join(c["source"])) for c in nb["cells"]]


def test_celulas_de_codigo_compilam():
    for tipo, fonte in _celulas():
        if tipo == "code":
            limpo = "\n".join(l for l in fonte.splitlines() if not l.lstrip().startswith(("!", "%")))
            ast.parse(limpo)


def test_sem_credenciais_literais():
    texto = NB.read_text(encoding="utf-8")
    assert not re.search(r"emqxsl\.com\"", texto)
    assert not re.search(r"(MQTT_SENHA|senha)\s*=\s*\"[^\"$]", texto, re.I)
    assert "userdata.get" in texto


def test_publica_com_servidor_loja_e_outputs_limpos():
    nb = json.loads(NB.read_text(encoding="utf-8"))
    assert all(not c.get("outputs") for c in nb["cells"] if c["cell_type"] == "code")
    codigo = [f for t, f in _celulas() if t == "code"]
    assert "ServidorLoja" in codigo[-1] and "KeyboardInterrupt" in codigo[-1]
