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

    # Kandinsky ImageSR Video (video/image upscaling). It drives the LVNodes pack
    # "ComfyUI-Kandinsky-ImageSR", which is only published as a folder of the model's
    # Hugging Face repo, so that folder is fetched next to it.
    {"url": "https://github.com/jerg-git/ComfyUI-Kandinsky-ImageSR-Video.git", "commands": [
        "python -c \"from huggingface_hub import snapshot_download as d; "
        "d('lvladikov/Kandinsky-ImageSR-2.0-Prune-2.7B', allow_patterns='comfyui/ComfyUI-Kandinsky-ImageSR/*', local_dir='/tmp/lvnodes')\" "
        "&& cp -r /tmp/lvnodes/comfyui/ComfyUI-Kandinsky-ImageSR ../ComfyUI-Kandinsky-ImageSR "
        "&& test -f ../ComfyUI-Kandinsky-ImageSR/__init__.py && rm -rf /tmp/lvnodes",
    ]},

    # Vidu S3 (video editing from a prompt and reference pictures). Community port of
    # shengshu-ai/Vidu-S3 that runs on one GPU. Pinned to a release tag: its lock file names
    # the exact weight files, which models.py downloads (see "Vidu S3 Editing Mini" there).
    {"url": "https://github.com/T8mars/Comfyui-Vidu-S3-T8.git", "branch": "v0.3.1",
     "requirements": ["requirements.txt"], "ext_deps": ["imageio-ffmpeg"]},
]
