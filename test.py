import ray
import torch
import torch.distributed as dist
import os
import time
import logging

# --- 新增：日志配置 ---
def setup_logger(log_file="ray_cluster_test.log"):
    # 创建 logger
    logger = logging.getLogger("RayTest")
    logger.setLevel(logging.INFO)
    
    # 清除已有的 handler (防止重复打印)
    if logger.hasHandlers():
        logger.handlers.clear()

    # 1. 文件处理器 (写入文件)
    file_handler = logging.FileHandler(log_file, mode='w', encoding='utf-8')
    file_handler.setLevel(logging.INFO)
    # 设置格式 (仅内容，不带时间戳，保持表格整洁)
    formatter = logging.Formatter('%(message)s')
    file_handler.setFormatter(formatter)

    # 2. 控制台处理器 (输出到屏幕)
    console_handler = logging.StreamHandler()
    console_handler.setLevel(logging.INFO)
    console_handler.setFormatter(formatter)

    # 添加到 logger
    logger.addHandler(file_handler)
    logger.addHandler(console_handler)
    
    return logger

# 初始化日志 (全局可用)
logger = setup_logger()

# 定义使用的 GPU 数量
NUM_GPUS = 8

# 1. 初始化 Ray
ray.init(address="auto", ignore_reinit_error=True)

@ray.remote(num_gpus=1)
class GPUWorker:
    def __init__(self, rank, world_size):
        self.rank = rank
        self.world_size = world_size
        
    def setup_distributed(self, master_addr, master_port):
        """
        初始化 PyTorch 分布式环境 (NCCL)
        """
        os.environ["MASTER_ADDR"] = master_addr
        os.environ["MASTER_PORT"] = str(master_port)
        os.environ["RANK"] = str(self.rank)
        os.environ["WORLD_SIZE"] = str(self.world_size)
        
        # 4090 必须使用 NCCL 后端
        dist.init_process_group(backend="nccl", init_method="env://")
        
        # 设置当前设备
        torch.cuda.set_device(0) 
        return f"Rank {self.rank} initialized on {torch.cuda.get_device_name(0)}"

    def run_compute_and_comm(self):
        """
        执行计算和通信测试
        """
        device = torch.device("cuda:0")
        
        # --- A. 显存 & 算力测试 ---
        size = 8192
        tensor_a = torch.randn(size, size, device=device)
        tensor_b = torch.randn(size, size, device=device)
        
        # 矩阵乘法
        start_time = time.time()
        result = torch.matmul(tensor_a, tensor_b)
        torch.cuda.synchronize()
        compute_time = time.time() - start_time
        
        # --- B. 通信测试 (NCCL AllReduce) ---
        comm_tensor = torch.tensor([1.0], device=device)
        
        try:
            dist.all_reduce(comm_tensor, op=dist.ReduceOp.SUM)
            comm_success = True
            comm_val = comm_tensor.item()
        except Exception as e:
            comm_success = False
            comm_val = str(e)

        return {
            "rank": self.rank,
            "gpu_name": torch.cuda.get_device_name(0),
            "compute_time": compute_time,
            "comm_result": comm_val,
            "success": comm_success
        }

# --- 主程序 Driver ---
if __name__ == "__main__":
    logger.info(f"Starting Ray Cluster Test on {NUM_GPUS} GPUs...")
    logger.info(f"Log will be saved to: {os.path.abspath('ray_cluster_test.log')}\n")

    # 1. 启动 Workers
    master_addr = "127.0.0.1"
    master_port = 29500
    
    workers = [GPUWorker.remote(rank, NUM_GPUS) for rank in range(NUM_GPUS)]
    
    # 2. 初始化分布式环境
    logger.info("Initializing NCCL Process Group across all GPUs...")
    init_refs = [w.setup_distributed.remote(master_addr, master_port) for w in workers]
    ray.get(init_refs)
    logger.info("NCCL Initialized. Starting Workload...")

    # 3. 并行触发计算
    task_refs = [w.run_compute_and_comm.remote() for w in workers]
    
    # 4. 收集结果
    results = ray.get(task_refs)
    
    # 5. 打印报告 (使用 logger.info 替代 print)
    logger.info("\n" + "="*65)
    logger.info(f"{'Rank':<5} | {'GPU':<20} | {'MatMul(s)':<10} | {'AllReduce Result'}")
    logger.info("-" * 65)
    
    success_count = 0
    for res in results:
        status = "OK" if res["comm_result"] == float(NUM_GPUS) else "FAIL"
        if status == "OK": success_count += 1
        logger.info(f"{res['rank']:<5} | {res['gpu_name']:<20} | {res['compute_time']:.4f}s    | {res['comm_result']} ({status})")
    
    logger.info("="*65)
    
    if success_count == NUM_GPUS:
        logger.info(f"\n✅ SUCCESS: All {NUM_GPUS} GPUs computed and communicated successfully!")
        logger.info("Your cluster is ready for tensor-parallel LLMs.")
    else:
        logger.info(f"\n❌ FAILURE: Only {success_count}/{NUM_GPUS} workers succeeded.")
        logger.info("Check NCCL_P2P_DISABLE=1 if using RTX 4090.")