#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Locust batch runner

Run Locust jobs across multiple workspaces with signal handling.

Original txt: run_locust.txt
"""

import os
import sys
import signal
import subprocess
import argparse
import datetime
from concurrent.futures import ThreadPoolExecutor as TPE, as_completed
import multiprocessing

def sig_handler(signum, frame):
    """
    信号处理：把信号发送到当前进程组，以便中断所有子进程。
    保持原脚本行为不变。
    """
    pgid = os.getpgrp()
    signal.signal(signum, signal.SIG_DFL)
    os.killpg(pgid, signum)

# 注册信号处理（和你原来脚本一致）
signal.signal(signal.SIGTERM, sig_handler)
signal.signal(signal.SIGINT, sig_handler)


def execute_locust(locust_bin, workspace):
    """
    最小修改版 execute_locust：
    - 保持原始传参形式：把输入文件参数构造成 workspace + '/' + xmlname，
      以尽量与原始脚本保持一致（例如 "4451080/4451080.xml"）。
    - 不改变子进程的 cwd（使用默认 None），以避免之前出现的
      workspace/cwd 下多层路径拼接导致找不到文件的问题。
    - 将 stdout/stderr 合并写入 workspace 下的 <basename>.log（追加模式）。
    """
    # 确保 workspace 存在（若 workspace 是相对路径也允许）
    if not os.path.isdir(workspace):
        raise FileNotFoundError("workspace not found: {}".format(workspace))

    # 日志文件放在 workspace 下
    log_name = os.path.basename(os.path.normpath(workspace)) + '.log'
    log_path = os.path.join(workspace, log_name)

    # 先打开日志文件，便于把任何早期检查错误写进去
    with open(log_path, 'a', encoding='utf-8') as lf:
        start_ts = datetime.datetime.now().isoformat()
        lf.write('\n\n=== RUN START: {} ===\n'.format(start_ts))
        lf.write('Workspace: {}\n'.format(workspace))

        # 列出 workspace 文件，查找 .xml 输入（保持原来逻辑：必须正好 1 个）
        try:
            all_files = os.listdir(workspace)
        except Exception as e:
            lf.write('ERROR listing workspace files: {}\n'.format(repr(e)))
            lf.flush()
            raise

        xml_files = [f for f in all_files if f.endswith('.xml')]
        if len(xml_files) != 1:
            msg = 'cannot determine the input file for `{}` (found {})'.format(workspace, len(xml_files))
            lf.write(msg + '\n')
            lf.flush()
            raise FileNotFoundError(msg)

        xml_filename = xml_files[0]

        # 构造传入子进程的 xml 参数：保持原始形式 workspace/xml_filename
        # （如果 workspace 是相对路径，会得到类似 "4451080/4451080.xml"）
        input_arg = os.path.join(workspace, xml_filename)

        # 确认 locust_bin 可执行（保持检查）
        locust_bin = os.path.abspath(locust_bin)
        if not os.path.isfile(locust_bin) or not os.access(locust_bin, os.X_OK):
            msg = 'locust binary not found or not executable: {}'.format(locust_bin)
            lf.write(msg + '\n')
            lf.flush()
            raise FileNotFoundError(msg)

        # 组装命令，注意这里把 input_arg 作为传入参数（与原始脚本一致的相对/混合形式）
        command = [locust_bin, input_arg]
        lf.write('Command: {}\n\n'.format(' '.join(command)))
        lf.flush()

        # 保持原始行为：不更改子进程 cwd（cwd=None），以复现原来命令解析方式
        # 仅在控制台打印简短提示，便于交互观察（不会影响日志内容）
        print('[run] workspace={} command={}'.format(workspace, ' '.join(command)))

        try:
            # 将 stdout/stderr 都写入 log（文本模式，追加）
            subprocess.run(command, cwd=None, check=True, stdout=lf, stderr=subprocess.STDOUT, text=True)
            lf.write('\n=== RUN FINISHED: {} ===\n'.format(datetime.datetime.now().isoformat()))
            lf.flush()
        except subprocess.CalledProcessError as e:
            # 把返回码写进日志，便于排查（例如 returncode 118）
            lf.write('\n=== RUN ERROR ({}): returncode={} ===\n'.format(datetime.datetime.now().isoformat(), e.returncode))
            lf.flush()
            # 重新抛出以便上层收集失败信息（保持原有流程）
            raise
        except Exception as e:
            lf.write('\n=== RUN ERROR ({}): {} ===\n'.format(datetime.datetime.now().isoformat(), repr(e)))
            lf.flush()
            raise


def async_execute_locust(locust_bin, workspaces, jobs):
    """
    并发调度函数（保持你原来的并发策略，仅做最小改动）：
    - jobs: 用户指定的并行任务数
    - 限制为最小值：len(workspaces), jobs, cpu_count
    """
    cpu_count = multiprocessing.cpu_count()
    worker_num = min(len(workspaces), jobs, cpu_count)
    if worker_num <= 0:
        return

    failed_msg = dict()
    # 使用线程池并行执行（保持原来的并发策略）
    with TPE(max_workers=worker_num) as executor:
        # 提交任务并记录 future->workspace 映射，便于出错时定位
        futures = {executor.submit(execute_locust, locust_bin, workspace): workspace for workspace in workspaces}
        for future in as_completed(futures):
            try:
                future.result()
            except Exception as e:
                failed_msg[futures[future]] = str(e)

    if failed_msg:
        for input_file, msg in failed_msg.items():
            print('{} failed. Error message: {}'.format(input_file, msg))
        # 保持原脚本在失败时退出的行为
        sys.exit(1)


def main(args):
    parser = argparse.ArgumentParser(description='Run locust concurrently.')
    parser.add_argument('-b', '--bin', help='the path of locust program', default='/usr/local/bin/locust')
    parser.add_argument('-j', '--jobs', type=int, default=(multiprocessing.cpu_count() // 2),
                        help='number of parallel jobs')
    parser.add_argument('workspaces', nargs='+', default=[],
                        help='the workspaces for locust')
    args = parser.parse_args(args)
    async_execute_locust(args.bin, args.workspaces, args.jobs)


if __name__ == '__main__':
    main(sys.argv[1:])
