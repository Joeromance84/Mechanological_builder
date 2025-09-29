import subprocess
import sys

def check_env():
    try:
        subprocess.run(['pip', 'check'], check=True)
        print('Environment OK')
    except subprocess.CalledProcessError as e:
        print('Env check failed:', e)

def run_task(task):
    print('Running task:', task)
    subprocess.run(task, shell=True)

if __name__ == '__main__':
    if '--check-env' in sys.argv:
        check_env()
    elif '--run-task' in sys.argv:
        index = sys.argv.index('--run-task') + 1
        if index < len(sys.argv):
            run_task(sys.argv[index])
