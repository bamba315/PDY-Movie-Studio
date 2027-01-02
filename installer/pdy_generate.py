"""Runs Wan 2.2's generate.py with two adjustments for a Windows PC.

The bundled Wan code is not modified.
"""
import os
import runpy
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import wan  # noqa: E402
from wan.configs import SUPPORTED_SIZES  # noqa: E402
from wan.modules import attention  # noqa: E402

# flash_attn has no ordinary Windows install. Without it, use PyTorch's own attention.
if not (attention.FLASH_ATTN_2_AVAILABLE or attention.FLASH_ATTN_3_AVAILABLE):
    original = attention.flash_attention
    for name, module in list(sys.modules.items()):
        if name.startswith("wan.") and getattr(module, "flash_attention", None) is original:
            module.flash_attention = attention.attention

# The studio also offers 480P for the 5B model.
SUPPORTED_SIZES["ti2v-5B"] = ("704*1280", "1280*704", "480*832", "832*480")

sys.argv[0] = os.path.join(HERE, "generate.py")
runpy.run_path(sys.argv[0], run_name="__main__")
