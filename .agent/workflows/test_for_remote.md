---
description: Run Ray distributed test on remote server via SSH
---

1. Start Ray Head
   - **Step 1: Connect**
     Open a terminal and connect to the remote server.
     ```bash
     ssh -p 32506 root@117.145.189.133
     ```
   - **Step 2: Initialize & Start Ray**
     Once connected, paste the following commands to set up the environment and start the head node.
     ```bash
     source ~/.bashrc
     export NCCL_P2P_DISABLE=1
     ray stop
     ray start --head --dashboard-host=0.0.0.0
     ```

2. Run Test Script
   - **Step 1: Connect**
     Open a **new** terminal and connect to the remote server.
     ```bash
     ssh -p 32506 root@117.145.189.133
     ```
   - **Step 2: Run Test**
     Once connected, paste the following commands to run the test script.
     ```bash
     source ~/.bashrc
     cd ~/Vibe-Code
     export NCCL_P2P_DISABLE=1
     python test.py
     ```

3. Verify Results
   - **Step 1: Connect**
     (Optional) Open a terminal or use an existing one.
     ```bash
     ssh -p 32506 root@117.145.189.133
     ```
   - **Step 2: Check Logs**
     ```bash
     cat ~/Vibe-Code/ray_cluster_test.log
     ```
   - **Success Criteria**: Look for "SUCCESS: All 8 GPUs computed and communicated successfully!"
