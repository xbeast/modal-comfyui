models = [
    # --- Qwen-Image 2.1 (existing) ---
    {"repo_id": "Comfy-Org/Qwen-Image-2.1", "filename": "diffusion_models/qwen_image_2.1_int8_convrot.safetensors", "model_dir": "diffusion_models"},
    {"repo_id": "Comfy-Org/Qwen-Image-2.1", "filename": "text_encoders/qwen3vl_8b_int8_convrot.safetensors", "model_dir": "text_encoders"},
    {"repo_id": "Comfy-Org/Qwen-Image-2.1", "filename": "vae/qwen_image_2.1_vae_bf16.safetensors", "model_dir": "vae"},

    # --- Krea 2: diffusion model ---
    {"repo_id": "Kutches/Kr3a", "filename": "krea2_raw_fp8_scaled.safetensors", "model_dir": "diffusion_models"},

    # --- Krea 2: text encoders ---
    {"repo_id": "Comfy-Org/Qwen3-VL", "filename": "text_encoders/qwen3vl_4b_fp8_scaled.safetensors", "model_dir": "text_encoders"},
    {"repo_id": "Comfy-Org/Qwen3-VL", "filename": "text_encoders/qwen3vl_4b_bf16.safetensors", "model_dir": "text_encoders"},
    {"repo_id": "Comfy-Org/PixelDiT", "filename": "text_encoders/gemma_2_2b_it_elm_bf16.safetensors", "model_dir": "text_encoders"},
    {"repo_id": "alienmafio/my-krea2-loras", "filename": "qwen3VL4BAbliteratedComfyui_v10.safetensors", "model_dir": "text_encoders"},

    # --- Krea 2: VAEs ---
    {"repo_id": "Comfy-Org/Qwen-Image_ComfyUI", "filename": "split_files/vae/qwen_image_vae.safetensors", "model_dir": "vae"},
    {"repo_id": "Kijai/WanVideo_comfy", "filename": "Wan2_1_VAE_fp32.safetensors", "model_dir": "vae"},

    # --- Krea 2: LoRAs (other repos) ---
    {"repo_id": "Comfy-Org/Krea-2", "filename": "loras/krea2_turbo_lora_rank_64_bf16.safetensors", "model_dir": "loras"},
    {"repo_id": "reverentelusarca/krea2-detail-enhancer-edit-lora", "filename": "krea-detail-enhancer-exp.safetensors", "model_dir": "loras"},
]

# --- Krea 2: LoRAs (alienmafio/my-krea2-loras) ---
_alienmafio_loras = [
    "my_lora_amf01_final.safetensors",
    "my_lora_prat01_000005000.safetensors",
    "ultra_real_krea2_v1.safetensors",
    "krea2filterbypass.safetensors",
    "MysticXXX_KREA2_v1.safetensors",
    "PussyHM_krea2_epoch10.safetensors",
    "MysticXXX_KREA2_v2_stripped.safetensors",
    "RealisticSnapshotKrea2.safetensors",
    "bloomgirls-ultrarealism-krea2_4k.safetensors",
    "inline-skin-lora-krea-2-raw.safetensors",
    "krea-smartphone-photo-slider.safetensors",
    "realism_engine_krea2_v2.safetensors",
]
models += [
    {"repo_id": "alienmafio/my-krea2-loras", "filename": f, "model_dir": "loras"}
    for f in _alienmafio_loras
]

# --- CivitAI (token from custom-secret) ---
models_ext = [
    {"url": "https://civitai.red/api/download/models/3187539?fileId=3068237",
     "filename": "FinePorn_v4_TURBO.safetensors", "model_dir": "diffusion_models"},
    {"url": "https://civitai.com/api/download/models/3178129?fileId=3058984",
     "filename": "Realism_by_Stable_Yogi_Krea2.safetensors", "model_dir": "diffusion_models"},
]

# --- MiniMax H3 (native stack) ---
models += [
    {"repo_id": "FastVideo/FastVideo-FastH3-Comfy", "filename": "diffusion_models/fastvideo_fasth3_8step_v2_pruned_int8_convrot.safetensors", "model_dir": "diffusion_models"},
    {"repo_id": "Comfy-Org/MiniMax-H3", "filename": "text_encoders/qwen3vl_32b_minimax_h3_nvfp4_awq.safetensors", "model_dir": "text_encoders"},
    {"repo_id": "Comfy-Org/MiniMax-H3", "filename": "vae/minimax_h3_video_vae_fp16.safetensors", "model_dir": "vae"},
    {"repo_id": "Comfy-Org/MiniMax-H3", "filename": "vae/minimax_h3_audio_vae_fp32.safetensors", "model_dir": "vae"},
    {"repo_id": "Comfy-Org/MiniMax-H3", "filename": "vae/minimax_h3_video_vae_int8_convrot.safetensors", "model_dir": "vae"},
    {"repo_id": "Kijai/MiniMax-H3-TAE", "filename": "vae_approx/taeh3.safetensors", "model_dir": "vae_approx"},
    {"repo_id": "fal/MiniMax-H3-Realism-People-LoRA", "filename": "h3-realism-people-t2v-i2v-r2v.safetensors", "model_dir": "loras"},
    {"repo_id": "prithivMLmods/MiniMax-H3-Facial-Realism-CloseUp", "filename": "minimax-h3-facial-realism-closeup-cp2000.safetensors", "model_dir": "loras"},
]

# --- CivitAI LoRA ---
models_ext += [
    {"url": "https://civitai.red/api/download/models/3351951?fileId=3239181",
     "filename": "qwenimage_special.safetensors", "model_dir": "loras"},
]


# --- CivitAI LoRA ---
models_ext += [
    {"url": "https://civitai.red/api/download/models/3306139?fileId=3191174",
     "filename": "minimax_h3_real_movements.safetensors", "model_dir": "loras"},
]

# ALL FILES: malcolmrey/minimaxh3 -> refmods
models += [
]

# refmods (selected)
models += [
    {"repo_id": "malcolmrey/minimaxh3", "filename": "minimaxh3_aishwaryalekshmi_v1_refmod.safetensors", "model_dir": "refmods"},
    {"repo_id": "malcolmrey/minimaxh3", "filename": "minimaxh3_alanahpearce_v1_reflora.safetensors", "model_dir": "refmods"},
    {"repo_id": "malcolmrey/minimaxh3", "filename": "minimaxh3_alanahpearce_v1_refmod.safetensors", "model_dir": "refmods"},
    {"repo_id": "malcolmrey/minimaxh3", "filename": "minimaxh3_amalapaul_v1_refmod.safetensors", "model_dir": "refmods"},
    {"repo_id": "malcolmrey/minimaxh3", "filename": "minimaxh3_anupamaparameswaran_v1_refmod.safetensors", "model_dir": "refmods"},
    {"repo_id": "malcolmrey/minimaxh3", "filename": "minimaxh3_drewbarrymore_v1_refmod.safetensors", "model_dir": "refmods"},
    {"repo_id": "malcolmrey/minimaxh3", "filename": "minimaxh3_janvhikapoor_v1_refmod.safetensors", "model_dir": "refmods"},
    {"repo_id": "malcolmrey/minimaxh3", "filename": "minimaxh3_kaleycuoco_v1_refmod.safetensors", "model_dir": "refmods"},
    {"repo_id": "malcolmrey/minimaxh3", "filename": "minimaxh3_katewinslet_v1_refmod.safetensors", "model_dir": "refmods"},
    {"repo_id": "malcolmrey/minimaxh3", "filename": "minimaxh3_kiaraadvani_v1_refmod.safetensors", "model_dir": "refmods"},
    {"repo_id": "malcolmrey/minimaxh3", "filename": "minimaxh3_meganfox_v1_refmod.safetensors", "model_dir": "refmods"},
    {"repo_id": "malcolmrey/minimaxh3", "filename": "minimaxh3_miakhalifa_v1_refmod.safetensors", "model_dir": "refmods"},
    {"repo_id": "malcolmrey/minimaxh3", "filename": "minimaxh3_rashmikamandanna_v1_refmod.safetensors", "model_dir": "refmods"},
    {"repo_id": "malcolmrey/minimaxh3", "filename": "minimaxh3_scarlettjohansson_v1_refmod.safetensors", "model_dir": "refmods"},
    {"repo_id": "malcolmrey/minimaxh3", "filename": "minimaxh3_shraddhakapoor_v1_refmod.safetensors", "model_dir": "refmods"},
    {"repo_id": "malcolmrey/minimaxh3", "filename": "minimaxh3_sreeleela_v1_refmod.safetensors", "model_dir": "refmods"},
    {"repo_id": "malcolmrey/minimaxh3", "filename": "minimaxh3_tamannaahbhatia_v1_refmod.safetensors", "model_dir": "refmods"},
    {"repo_id": "malcolmrey/minimaxh3", "filename": "minimaxh3_tamannabhatia_v1_refmod.safetensors", "model_dir": "refmods"},
    {"repo_id": "malcolmrey/minimaxh3", "filename": "minimaxh3_trishakrishnan_v1_refmod.safetensors", "model_dir": "refmods"},
    {"repo_id": "malcolmrey/minimaxh3", "filename": "minimaxh3_zareenkhan_v1_refmod.safetensors", "model_dir": "refmods"},
]
models += [{"repo_id": "Playtime-AI/Minimax_H3-Megan_Fox", "filename": "MM-H3 - Megan Fox v1.1.safetensors", "model_dir": "loras"}]
models += [{"repo_id": "Playtime-AI/Minimax_H3-Millie_Bobby_Brown", "filename": "MM-H3 - Millie Bobby Brown.safetensors", "model_dir": "loras"}]
models += [{"repo_id": "Playtime-AI/Minimax_H3-Salma_Hayek", "filename": "MM-H3 - Salma Hayek.safetensors", "model_dir": "loras"}]
models += [{"repo_id": "Playtime-AI/Minimax_H3-Sydney_Sweeney", "filename": "MM-H3 - Sydney Sweeney.safetensors", "model_dir": "loras"}]
models += [{"repo_id": "Playtime-AI/Krea_2-Sofia_Vergara", "filename": "Krea 2 - Sofia Vergara.safetensors", "model_dir": "loras"}]
models_ext += [{"url": "https://civitai.red/api/download/models/3357315?fileId=3244894", "filename": "qwen2.1WFSNv2.0.safetensors", "model_dir": "loras"}]
models_ext += [{"url": "https://civitai.red/api/download/models/3362792?fileId=3250615", "filename": "MMH3_dgystyle_side.safetensors", "model_dir": "loras"}]
models_ext += [{"url": "https://civitai.red/api/download/models/3322340?fileId=3208023", "filename": "MMH3_cgrl_ride.safetensors", "model_dir": "loras"}]
models_ext += [{"url": "https://civitai.red/api/download/models/3356770?fileId=3244322", "filename": "MMH3_Mis_Dog.safetensors", "model_dir": "loras"}]
models += [{"repo_id": "Noctaluna/Noct-Q-Uncensored-Qwen-Image-2.1", "filename": "NoctQ_V4_int8_convrot.safetensors", "model_dir": "diffusion_models"}]
models += [{"repo_id": "lodestones/Kroma", "filename": "kroma-v0.3.1-turbo-opd.safetensors", "model_dir": "diffusion_models"}]
models += [{"repo_id": "RudySen/Krea2-Realism-Checkpoint", "filename": "Krea2Realism_V1.safetensors", "model_dir": "diffusion_models"}]
models += [{"repo_id": "nif0/MOSS-Image-SFT-ComfyUI", "filename": "diffusion_models/moss_image_sft_int8_convrot.safetensors", "model_dir": "diffusion_models"}]
models += [{"repo_id": "nif0/MOSS-Image-SFT-ComfyUI", "filename": "text_encoders/qwen3.5_9b_moss_image_sft_w4a8_gptq.safetensors", "model_dir": "text_encoders"}]
models += [{"repo_id": "nif0/MOSS-Image-SFT-ComfyUI", "filename": "vae/moss_image_vae_bf16.safetensors", "model_dir": "vae"}]
models += [{"repo_id": "axiomofmind/Moss-image-nsfw-uncensored-lora", "filename": "pytorch_lora_weights.safetensors", "model_dir": "loras"}]
models += [{"repo_id": "alienmafio/moss-image", "filename": "prat_moss_v2.safetensors", "model_dir": "loras"}]
models += [{"repo_id": "alienmafio/moss-image", "filename": "prat_moss_v2_000004500.safetensors", "model_dir": "loras"}]
models += [{"repo_id": "Sentinel7/h3", "filename": "1406452/3269347/BreastGrab-H3_minimaxh3_3267477_epoch_6.safetensors", "model_dir": "loras"}]
models += [{"repo_id": "Sentinel7/h3", "filename": "1803312/3444113/spooning-sex-mh3-e34-az420.safetensors", "model_dir": "loras"}]
models += [{"repo_id": "f23gg/Krea-2-NSFW-V5", "filename": "Verite_realism.safetensors", "model_dir": "loras"}]
