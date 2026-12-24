# First: the models used by workflows/MiniMax H3 Ref2Video 2-Pass.json
# (a two-pass MiniMax H3 ref2va video: low-res sample -> LBH latent upscale -> high-res refine).
models = [
    # --- MiniMax H3 text encoder + VAEs (official Comfy-Org repack) ---
    # nvfp4_awq text encoder: made for Blackwell GPUs (RTX-PRO-6000 / B200); the panel warns on others.
    {"repo_id": "Comfy-Org/MiniMax-H3", "filename": "text_encoders/qwen3vl_32b_minimax_h3_nvfp4_awq.safetensors", "model_dir": "text_encoders"},
    {"repo_id": "Comfy-Org/MiniMax-H3", "filename": "vae/minimax_h3_video_vae_fp16.safetensors", "model_dir": "vae"},
    {"repo_id": "Comfy-Org/MiniMax-H3", "filename": "vae/minimax_h3_audio_vae_fp32.safetensors", "model_dir": "vae"},

    # --- Turbo LoRA (4-step ref2v distill, v0.1) ---
    {"repo_id": "lightx2v/Minimax-h3-Turbo", "filename": "minimax_h3_ref2v_turbo_4step_v0.1_comfyui_bf16.safetensors", "model_dir": "loras"},

    # --- LBH latent upscaler (3D conv v1, fp32) for the Comfyui_Minimax_h3_latent_Upscaler node.
    # The repo moved the file into a versioned folder; local_name keeps the name the workflow expects.
    {"repo_id": "LBH-123-AI/Minimax_h3_latent_Upscaler",
     "filename": "minimax_h3_latent_upscaler_3d_conv_v1/minimax_h3_latent_upscaler_3d_conv_v1_fp32.pth",
     "model_dir": "latent_upscale_models", "local_name": "minimax_h3_latent_upscaler_3d_fp32.pth"},

    # --- H3 Eros Max beta3: the TURBO-hybrid int8_convrot file (21 GB). Same bytes as the primary
    # download of Civitai model 2851079 / version 3263322 (SHA256 96eb49ae...), which Civitai names
    # h3ErosMax_beta3.safetensors; local_name keeps that name for the workflow.
    {"repo_id": "TenStrip/10Eros-Max", "filename": "10Eros_Max_h3_TURBO-hybrid_beta3_int8_convrot.safetensors",
     "revision": "e2411fbe43e7a4629e271aba9aad68fe3a5c0137", "model_dir": "diffusion_models",
     "local_name": "h3ErosMax_beta3.safetensors"},
]

# --- CivitAI downloads (token from custom-secret): none needed ---
models_ext = []

# --- Simple H3 Image (Artfat) workflow: GGUF text encoder, light VAE, turbo LoRAs, prompter LLM, SeedVR2 ---
# Needs the node packs under "Simple H3 Image" in plugins.py. The ComfyUI version is saved on
# the volume as "Simple H3 Image (Artfat)"; the LLM and SEEDVR2 files are used only there.
models += [
    {"repo_id": "Comfy-Org/MiniMax-H3-Image", "filename": "diffusion_models/minimax_h3_image_pruned_int8_convrot.safetensors", "model_dir": "diffusion_models"},
    {"repo_id": "akhaliq/minimax-h3-image-pdmd-2step", "filename": "minimax_h3_pdmd_2nfe_comfyui.safetensors", "model_dir": "loras"},
    {"repo_id": "Abiray/MiniMax-H3-GGUF", "filename": "text_encoders/qwen3vl_32b_minimax_h3-Q4_K_M.gguf", "revision": "9fc3454d3ebe1be1bade862cd4a5011f325a22cb", "model_dir": "text_encoders"},
    {"repo_id": "Kijai/MiniMax-H3-experimental", "filename": "minimax_h3_lynnreal_light_vae_int8_convrot.safetensors", "revision": "43680538b2fc75274b1852b41b1e9cc7956b5dfb", "model_dir": "vae"},
    # Turn on only the one matching the step count, at 0.4 (6 steps needs none)
    {"repo_id": "lightx2v/Minimax-H3-Turbo-Fusion", "filename": "pruned/minimax_h3_ref2v_turbo_fusion_4step_v1.0_lite_r32_pruned_comfyui.safetensors", "revision": "660ce29d8082a504bc14bf6b7299e60441c05633", "model_dir": "loras"},
    {"repo_id": "lightx2v/Minimax-H3-Turbo-Fusion", "filename": "pruned/minimax_h3_ref2v_turbo_fusion_8step_v1.0_lite_r32_pruned_comfyui.safetensors", "revision": "660ce29d8082a504bc14bf6b7299e60441c05633", "model_dir": "loras"},
    {"repo_id": "0bserverx/Qwen3.8-27B-Heretic-Abliterated-Uncensored-GGUF", "filename": "RVN-Q4_K_M-multilingual-mtp.gguf", "revision": "ab8d7bd81d03117501e4da60cccdff4c80f0eea0", "model_dir": "LLM"},
    {"repo_id": "0bserverx/Qwen3.8-27B-Heretic-Abliterated-Uncensored-GGUF", "filename": "mmproj-Qwen3.8-27B-Q8_0.gguf", "revision": "ab8d7bd81d03117501e4da60cccdff4c80f0eea0", "model_dir": "LLM"},
    {"repo_id": "numz/SeedVR2_comfyUI", "filename": "seedvr2_ema_3b_fp16.safetensors", "revision": "09ced71023636e9bc8cdf9cdecfb2625d1e691e8", "model_dir": "SEEDVR2"},
    {"repo_id": "numz/SeedVR2_comfyUI", "filename": "ema_vae_fp16.safetensors", "revision": "09ced71023636e9bc8cdf9cdecfb2625d1e691e8", "model_dir": "SEEDVR2"},
]
models_ext += [
    # Candid Amateur iPhone, H3 Image version: 0.7
    {"url": "https://civitai.com/api/download/models/3492213?fileId=3402025", "filename": "cndamiph_Candid_Amateur_iPhone_H3Image_v1.safetensors", "model_dir": "loras"},
]
