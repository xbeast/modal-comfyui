# Only the models used by workflows/MiniMax H3 Ref2Video 2-Pass.json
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
