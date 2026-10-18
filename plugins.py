comfy_plugins = [
    # base
    "comfyui-kjnodes",
    "comfyui-videohelpersuite",
    "ComfyUI-Crystools",

    # Krea 2 + shared
    "comfyui-impact-pack",
    "comfyui-impact-subpack",
    "comfyui-custom-scripts",
    "comfyui_layerstyle",
    "comfyui-easy-use",
    "RES4LYF",
    "cg-use-everywhere",
    "was-node-suite-comfyui",
    "comfyui-image-saver",
    "crt-nodes",
]

comfy_plugins_ext = [
    {"url": "https://github.com/Echoflare/ComfyUI-Reverse-Proxy-Fix.git"},
    {"url": "https://github.com/rgthree/rgthree-comfy.git"},

    # Krea 2
    {"url": "https://github.com/numz/ComfyUI-SeedVR2_VideoUpscaler.git", "requirements": ["requirements.txt"]},
    # {"url": "https://github.com/capitan01R/ComfyUI-Krea2T-Enhancer.git"},

    # MOSS-Image
    {"url": "https://github.com/OpenMOSS/MOSS-Image.git", "commands": ["python comfyui/install.py --comfy-root /root/comfy/ComfyUI"]},
    
    # MiniMax H3
    {"url": "https://github.com/Luisacaotica/ComfyUI-MiniMaxH3Mod.git"},
    {"url": "https://github.com/FranckyB/ComfyUI-H3RefModPicker.git"},
    {"url": "https://github.com/shuaixn/ComfyUI-MiniMaxH3DualClockSampler.git"},
    {"url": "https://github.com/GACLove/ComfyUI-VFI.git"},
    {"url": "https://github.com/obvpm/comfyui-obvpm.git"},
    {"url": "https://github.com/PlagueKind/ComfyUI-PlagueKind-Nodes.git"},
    {"url": "https://github.com/DemonGatanjieu/Anomalous_Model_Browser.git"},
]
