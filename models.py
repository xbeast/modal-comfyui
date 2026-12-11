models = [
    # --- Qwen-Image 2.1 (existing) ---
    {"repo_id": "Comfy-Org/Qwen-Image-2.1", "filename": "diffusion_models/qwen_image_2.1_int8_convrot.safetensors", "model_dir": "diffusion_models"},
    {"repo_id": "Comfy-Org/Qwen-Image-2.1", "filename": "text_encoders/qwen3vl_8b_int8_convrot.safetensors", "model_dir": "text_encoders"},
    {"repo_id": "Comfy-Org/Qwen-Image-2.1", "filename": "vae/qwen_image_2.1_vae_bf16.safetensors", "model_dir": "vae"},


    # --- Krea 2: diffusion models (official Comfy-Org, 2026-11 upgrade; replaces Kutches/Kr3a fp8) ---
    {"repo_id": "Comfy-Org/Krea-2", "filename": "diffusion_models/krea2_raw_int8_convrot.safetensors", "model_dir": "diffusion_models"},
    {"repo_id": "Comfy-Org/Krea-2", "filename": "diffusion_models/krea2_turbo_int8_convrot.safetensors", "model_dir": "diffusion_models"},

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
    # 2026-11 upgrade: official ref2va + top community finetune (replaces FastVideo FastH3 8-step v2)
    {"repo_id": "Comfy-Org/MiniMax-H3", "filename": "diffusion_models/minimax_h3_ref2va_pruned_int8_convrot.safetensors", "model_dir": "diffusion_models"},
    {"repo_id": "WarmBloodAban/Minimax-h3_Singularity", "filename": "Minimax-h3_Singularity_ref2va_v2_pruned_int8.safetensors", "model_dir": "diffusion_models"},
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
models += [{"repo_id": "axiomofmind/Moss-image-nsfw-uncensored-lora", "filename": "pytorch_lora_weights.safetensors", "model_dir": "loras"}]
models += [{"repo_id": "alienmafio/moss-image", "filename": "prat_moss_v2.safetensors", "model_dir": "loras"}]
models += [{"repo_id": "alienmafio/moss-image", "filename": "prat_moss_v2_000004500.safetensors", "model_dir": "loras"}]
models += [{"repo_id": "Sentinel7/h3", "filename": "1406452/3269347/BreastGrab-H3_minimaxh3_3267477_epoch_6.safetensors", "model_dir": "loras"}]
models += [{"repo_id": "Sentinel7/h3", "filename": "1803312/3444113/spooning-sex-mh3-e34-az420.safetensors", "model_dir": "loras"}]
models += [{"repo_id": "f23gg/Krea-2-NSFW-V5", "filename": "Verite_realism.safetensors", "model_dir": "loras"}]

# =====================================================================
# 2026-11 model-family upgrade (Krea 2 / MiniMax H3 / MOSS-Image)
# =====================================================================

# --- MOSS-Image: official Comfy-Org native stack (replaces nif0/MOSS-Image-SFT-ComfyUI) ---
# Needs ComfyUI with native MOSS support (>= 0.43.0; comfyui.py pins 0.48.0).
models += [
    {"repo_id": "Comfy-Org/MOSS-Image", "filename": "diffusion_models/moss_image_sft_int8_convrot.safetensors", "model_dir": "diffusion_models"},
    {"repo_id": "MATLOWAI/MOSS-Image-SFT-DeBand-int8", "filename": "moss_image_sft_deband_int8_convrot.safetensors", "model_dir": "diffusion_models"},
    {"repo_id": "Comfy-Org/MOSS-Image", "filename": "text_encoders/qwen3.5_9b_int8_convrot.safetensors", "model_dir": "text_encoders"},
    {"repo_id": "Comfy-Org/MOSS-Image", "filename": "vae/flux2-vae.safetensors", "model_dir": "vae"},
]

# --- Krea 2: new LoRAs ---
models += [
    {"repo_id": "lvladikov/Krea2-Turbo-Distill-4step-LoRA", "filename": "krea2_turbo_4step_rank_64_lora_comfyui.safetensors", "model_dir": "loras"},
    {"repo_id": "gokaygokay/Krea-2-Realism-LoRA", "filename": "krea2_realism_lora.safetensors", "model_dir": "loras"},
    {"repo_id": "RudySen/Krea2-realism-V2", "filename": "Krea2-realism-V2.safetensors", "model_dir": "loras"},
]
models += [
    {"repo_id": "Comfy-Org/Krea-2", "filename": f"loras/krea2_{n}.safetensors", "model_dir": "loras"}
    for n in ("style_reference", "darkbrush", "dotmatrix", "kidsdrawing", "neondrip",
              "rainywindow", "retroanime", "softwatercolor", "sunsetblur", "vintagetarot")
]

# --- MiniMax H3: new LoRAs + official effect embeddings ---
models += [
    {"repo_id": "lightx2v/Minimax-h3-Turbo", "filename": "minimax_h3_ref2v_turbo_8step_v1.1_768p_comfyui_bf16.safetensors", "model_dir": "loras"},
    {"repo_id": "lightx2v/Minimax-h3-Turbo", "filename": "minimax_h3_ref2v_turbo_4step_v1.0_768p_comfyui_bf16.safetensors", "model_dir": "loras"},
    {"repo_id": "Comfy-Org/MiniMax-H3", "filename": "loras/pika_h3_flex_ref2va_v1_bf16.safetensors", "model_dir": "loras"},
]
models += [
    {"repo_id": "Comfy-Org/MiniMax-H3", "filename": f"embeddings/minimaxh3_{n}.safetensors", "model_dir": "embeddings"}
    for n in ("art_is_explosion", "blooming_flowers", "bullet_time", "dark_magic", "fire_breath",
              "four_seasons", "kiss_camera", "spiral_ascent", "storm_magic", "truman_show")
]

# --- MOSS-Image: new LoRAs ---
models += [
    {"repo_id": "lodestones/MOSS-Image-SFT-8-steps-dmd", "filename": "lora.safetensors", "model_dir": "loras",
     "local_name": "moss_image_sft_8step_dmd_lora.safetensors"},
    {"repo_id": "axiomofmind/Moss-image-beauty-lora", "filename": "MOSS-Image-Beauty-LoRA-ComfyUI.safetensors", "model_dir": "loras"},
    {"repo_id": "Comfy-Org/MOSS-Image", "filename": "loras/moss_image_edit_lora_rank_64_bf16.safetensors", "model_dir": "loras"},
    {"repo_id": "thedeoxen/MOSS-Image-pose-control-lora", "filename": "moss_image_sft_pose_control_lora.safetensors", "model_dir": "loras"},
]

# --- Sulphur-3 (SulphurAI/Sulphur-3): uncensored MiniMax H3 finetune, fl2va (T2V / first-frame I2V) ---
# Full bf16 (40 GB); used by workflows/Sulphur 3*.json. s3_raw_lora = Sulphur without its RL lora,
# meant for the official fl2va base (redundant on top of sulphur3_bf16).
models += [
    {"repo_id": "SulphurAI/Sulphur-3", "filename": "s3.safetensors", "model_dir": "diffusion_models",
     "local_name": "sulphur3_bf16.safetensors"},
    {"repo_id": "SulphurAI/Sulphur-3", "filename": "s3_raw_lora.safetensors", "model_dir": "loras",
     "local_name": "sulphur3_raw_lora.safetensors"},
]

# =====================================================================
# MiniMax H3 Image (2026-11): 33B text-to-image + multi-reference edit, 6-step distilled, no CFG.
# Native in ComfyUI >= 0.45 (MiniMaxH3ImageConditioning). Used by workflows/MiniMax H3 Image*.json
# =====================================================================
models += [
    # Official Comfy-Org repack. int8_convrot = Comfy-recommended format on cu130 / L40S (bf16 is 40 GB, w4a8 loses detail)
    {"repo_id": "Comfy-Org/MiniMax-H3-Image", "filename": "diffusion_models/minimax_h3_image_pruned_int8_convrot.safetensors", "model_dir": "diffusion_models"},
    {"repo_id": "Comfy-Org/MiniMax-H3-Image", "filename": "vae/minimax_h3_image_vae_fp16.safetensors", "model_dir": "vae"},
    # Text encoder: same Qwen3-VL 32B as H3 video. int8 is the template default and runs natively on L40S;
    # the nvfp4 file already in this list (Comfy-Org/MiniMax-H3, identical bytes) is the smaller Blackwell option.
    {"repo_id": "Comfy-Org/MiniMax-H3-Image", "filename": "text_encoders/qwen3vl_32b_minimax_h3_int8_convrot.safetensors", "model_dir": "text_encoders"},
    # Prompt enhancers for the "Enhance Prompt" switch (9B = template default, 27B = official H3-Image-PE, best quality)
    {"repo_id": "Comfy-Org/MiniMax-H3-Image", "filename": "text_encoders/qwen3.5_9b_w4a8_gptq.safetensors", "model_dir": "text_encoders"},
    {"repo_id": "Comfy-Org/MiniMax-H3-Image", "filename": "text_encoders/qwen3.8_27b_minimax_h3_image_pe_w4a8_gptq.safetensors", "model_dir": "text_encoders"},
]

# --- MiniMax H3 Image: LoRAs ---
models += [
    # speed: true 2-step (pDMD 2-NFE), ComfyUI layout. Steps 2, strength 1.0
    {"repo_id": "akhaliq/minimax-h3-image-pdmd-2step", "filename": "minimax_h3_pdmd_2nfe_comfyui.safetensors", "model_dir": "loras"},
    # style / realism: Seedream-like cinematic photo look. Trigger "seedreamstyle." at prompt start, 1.0
    {"repo_id": "Nebsh/Seedreamstyle-H3-6K", "filename": "Seedreamstyle_H3_Resume_6K.safetensors", "model_dir": "loras"},
    # selfie view change + object/art fusion (siraxe). fusion v0.3 at 0.4-0.8
    {"repo_id": "siraxe/H3_Image_experiments", "filename": "h3i_test_selfie_1112_ep7_0.3383.safetensors", "model_dir": "loras"},
    {"repo_id": "siraxe/H3_Image_experiments", "filename": "h3i_fusion_v0.3.safetensors", "model_dir": "loras"},
    # edit LoRAs (use the "MiniMax H3 Image Edit" workflow)
    {"repo_id": "akatz-ai/MiniMax-H3-Image-Character-Swap-LoRA", "filename": "h3_image_character_swap_v1.safetensors", "model_dir": "loras"},
    {"repo_id": "supermansundies/Minimax-H3-Image-Pose-Transfer-Lora", "filename": "minimax-h3-image_pose-transfer_v2.safetensors", "model_dir": "loras"},
    {"repo_id": "ausboss/MiniMax-H3-Image-Outpaint-LoRA", "filename": "minimax-h3-image-outpaint.safetensors", "model_dir": "loras"},
    # NSFW
    {"repo_id": "Tadness/FullNude", "filename": "FullNude.safetensors", "model_dir": "loras", "local_name": "h3i_FullNude.safetensors"},
    {"repo_id": "Sentinel7/minimax-h3-image", "filename": "2904630/3474852/big_naturals_v1.safetensors", "model_dir": "loras"},
    {"repo_id": "Sentinel7/minimax-h3-image", "filename": "3052536/3471708/Novarchi_H3Image_BreastSizeSlider_v1_step800.safetensors", "model_dir": "loras"},
    {"repo_id": "Sentinel7/minimax-h3-image", "filename": "380283/3482304/deepthroat_v1.safetensors", "model_dir": "loras"},
]

# --- Ideogram 4.6-dev (native from ComfyUI 0.48.0; non-commercial weights licence) ---
# GATED repo: the Hugging Face account behind HF_TOKEN must accept the licence on
# https://huggingface.co/ideogram-ai/Ideogram-4.6-dev-Comfy first, or the deploy fails here.
# One DiT for text-to-image and editing (no unconditional model, BasicGuider, 12 steps).
# Text encoder: stock Qwen3-VL-8B at full bf16; the magic prompt LoRA goes on that encoder
# only, for the Ideogram46MagicPrompt node. VAE: flux2-vae (already downloaded for MOSS-Image).
models += [
    {"repo_id": "ideogram-ai/Ideogram-4.6-dev-Comfy", "filename": "diffusion_models/ideogram_4.6_bf16.safetensors", "model_dir": "diffusion_models"},
    {"repo_id": "ideogram-ai/Ideogram-4.6-dev-Comfy", "filename": "loras/qwen3vl_8b_ideogram_4.6_magic_prompt_lora_bf16.safetensors", "model_dir": "loras"},
    {"repo_id": "Comfy-Org/Qwen3-VL", "filename": "text_encoders/qwen3vl_8b_bf16.safetensors", "model_dir": "text_encoders"},
]

# --- SeedVR2 3B (native ComfyUI nodes): image upscaling ---
models += [
    {"repo_id": "Comfy-Org/SeedVR2", "filename": "diffusion_models/seedvr2_3b_int8_convrot.safetensors", "model_dir": "diffusion_models"},
    {"repo_id": "Comfy-Org/SeedVR2", "filename": "vae/seedvr2_ema_vae_fp16.safetensors", "model_dir": "vae"},
]

# --- Kandinsky ImageSR 2.0 Prune 2.7B (LVNodes + Kandinsky ImageSR Video nodes): video/image upscaling ---
# One-step tiled upscaler working in FLUX.1's latent space, hence FLUX.1's VAE (ae.safetensors;
# Comfy-Org's ungated copy). Full bf16 file (4.3 GB); an int8_convrot one (2.2 GB) exists for small GPUs.
models += [
    {"repo_id": "lvladikov/Kandinsky-ImageSR-2.0-Prune-2.7B", "filename": "kandinsky_imagesr_2.0_2.7B.safetensors", "model_dir": "diffusion_models"},
    {"repo_id": "Comfy-Org/z_image_turbo", "filename": "split_files/vae/ae.safetensors", "model_dir": "vae"},
]
models += [{"repo_id": "RazzzHF/Realism_Engine_Ideogram_4.6", "filename": "Realism_Engine_Ideogram_4_6_V1.safetensors", "model_dir": "loras"}]

# =====================================================================
# Vidu S3 Editing Mini (2026-12): edits a video from a prompt and up to two reference pictures.
# Runs through the community node T8mars/Comfyui-Vidu-S3-T8 (see plugins.py), which wants the
# upstream folder layout under models/Vidu-S3 and checks every file's size against its lock
# file, hence the pinned revisions (they are the ones in the node's v0.3.1 models.lock.json).
# About 45 GiB. Used by workflows/Vidu S3 Video Edit.json.
# GATED repo: the Hugging Face account behind HF_TOKEN must accept the terms on
# https://huggingface.co/google/t5gemma-9b-9b-prefixlm-it first, or the deploy fails here.
# Licence: Vidu S3 Community Model License (not open source; read it before commercial use).
# =====================================================================
_vidu_s3 = {
    ("GensPI/Vidu-S3", "7c4b7ba85b3d9fad8e88eb46010ab4bd595ecaf6"): {
        "": ["LICENSE", "NOTICE", "THIRD_PARTY_NOTICES.md", "model_index.json"],
        "editing-mini/backbone/quantized": [
            "config.json", "export_manifest.json", "model.safetensors.index.json",
            "model-00001-of-00003.safetensors", "model-00002-of-00003.safetensors",
            "model-00003-of-00003.safetensors"],
        "refiner/editing/quantized": [
            "config.json", "export_manifest.json", "model.safetensors.index.json",
            "model-00001-of-00002.safetensors", "model-00002-of-00002.safetensors"],
        "lightvae": ["config.json", "decoder.safetensors"],
    },
    # text encoder: only the four encoder shards of T5Gemma are needed
    ("google/t5gemma-9b-9b-prefixlm-it", "b72b180286acafe42287e8287684dd49e0a7b846"): {
        "local/text_encoder": [
            "config.json", "generation_config.json", "model.safetensors.index.json",
            "special_tokens_map.json", "tokenizer.json", "tokenizer.model", "tokenizer_config.json",
            "model-00001-of-00009.safetensors", "model-00002-of-00009.safetensors",
            "model-00003-of-00009.safetensors", "model-00004-of-00009.safetensors"],
    },
    ("Wan-AI/Wan2.2-TI2V-5B", "921dbaf3f1674a56f47e83fb80a34bac8a8f203e"): {
        "local/video_vae": ["Wan2.2_VAE.pth"],
    },
}
models += [
    {"repo_id": repo, "revision": rev,
     # files of the Vidu repo keep their folder; the other repos hold theirs at the top level
     "filename": f"{folder}/{name}" if folder and repo == "GensPI/Vidu-S3" else name,
     "model_dir": f"Vidu-S3/{folder}" if folder else "Vidu-S3"}
    for (repo, rev), folders in _vidu_s3.items()
    for folder, names in folders.items()
    for name in names
]
