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

    # Simple H3 Image (Artfat) workflow. Pinned commits. Its DLSS5 pack is left out: that one
    # drives a native Windows D3D12 program and cannot run on Modal's Linux containers.
    {"url": "https://github.com/artfat-creator/comfyui-artfat-h3-sigmas-lite.git", "commands": ["git checkout -q 8ab0ded98f01c322eaded69f7f15e147c2c012e2"]},
    {"url": "https://github.com/artfat-creator/artfat-comfyui-llm-prompter-v2.git", "commands": ["git checkout -q c3118d70bdd86a2a7f49319cf60f81ee266d0193", "uv pip install --python $(command -v python) diskcache scipy gguf tqdm"]},
    {"url": "https://github.com/artfat-creator/ComfyUI-Artfat-Resolution.git", "commands": ["git checkout -q 68c054434dd5ae594b92540d76dddf56e6133ca4"]},
    {"url": "https://github.com/igorls/comfyui-h3-sampler.git", "commands": ["git checkout -q b50253713a8ae0936f88083c59cb3cdaadf752b4"]},
    {"url": "https://github.com/tritant/ComfyUI_Minimax_H3_Image_Conditioning_Plus.git", "commands": ["git checkout -q 983788e9bbb084534ccf6d532ae8130767f70472"]},
    {"url": "https://github.com/cicalooo/ComfyUI-H3-PowerLoraStack.git", "commands": ["git checkout -q 016b4b3f9ff1580bc31272dc82f986a7e47af8db"]},
    {"url": "https://github.com/city96/ComfyUI-GGUF.git", "commands": ["git checkout -q 6ea2651e7df66d7585f6ffee804b20e92fb38b8a", "uv pip install --python $(command -v python) 'gguf>=0.13.0' sentencepiece protobuf"]},
    {"url": "https://github.com/numz/ComfyUI-SeedVR2_VideoUpscaler.git", "commands": ["git checkout -q f7362118d67db1045f4374428a0f5c814c7d0b7a", "uv pip install --python $(command -v python) psutil einops 'omegaconf>=2.3.0' 'diffusers>=0.33.1' 'peft>=0.17.0' 'rotary_embedding_torch>=0.5.3' gguf matplotlib"]},
]
