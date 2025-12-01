from maia2 import train, utils

import torch
import gc

# Очистка перед обучением
gc.collect()
torch.cuda.empty_cache()

# Проверка свободной памяти
free, total = torch.cuda.mem_get_info()
print(f"Available GPU memory: {free/1024**3:.2f} GB")

cfg = utils.parse_args(cfg_file_path="./maia2_models/config.yaml")
train.run(cfg)
