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
    # {"url": "https://github.com/capitan01R/ComfyUI-Krea2T-Enhancer.git"},
    # Krea 2 Edit: instruction editing on Krea 2 (grounded encode + source patch nodes).
    # Pinned to v2.0.0, the release the V2 edit LoRAs in models.py need.
    {"url": "https://github.com/lbouaraba/comfyui-krea2edit.git", "branch": "v2.0.0"},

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
    # LBH latent upscaler (MinimaxH3LatentUpscaler3D), used by "MiniMax H3 Ref2Video 2-Pass".
    # Weights go in models/latent_upscale_models (see models.py).
    {"url": "https://github.com/LBH-123-AI/Comfyui_Minimax_h3_latent_Upscaler.git"},

    # Kandinsky ImageSR Video (video/image upscaling). It drives the LVNodes pack
    # "ComfyUI-Kandinsky-ImageSR", which is only published as a folder of the model's
    # Hugging Face repo, so that folder is fetched next to it.
    {"url": "https://github.com/jerg-git/ComfyUI-Kandinsky-ImageSR-Video.git", "commands": [
        "python -c \"from huggingface_hub import snapshot_download as d; "
        "d('lvladikov/Kandinsky-ImageSR-2.0-Prune-2.7B', allow_patterns='comfyui/ComfyUI-Kandinsky-ImageSR/*', local_dir='/tmp/lvnodes')\" "
        "&& cp -r /tmp/lvnodes/comfyui/ComfyUI-Kandinsky-ImageSR ../ComfyUI-Kandinsky-ImageSR "
        "&& test -f ../ComfyUI-Kandinsky-ImageSR/__init__.py && rm -rf /tmp/lvnodes",
    ]},
]
