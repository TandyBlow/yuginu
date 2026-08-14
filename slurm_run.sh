#!/bin/bash
#SBATCH --job-name=ygo_ga
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=48
#SBATCH --time=04:00:00
#SBATCH --mem=64G
#SBATCH --output=ygo_ga_%j.out
#SBATCH --error=ygo_ga_%j.err

cd $SLURM_SUBMIT_DIR

# 尝试多种 Python 路径
for py in python3 python /usr/bin/python3 /opt/anaconda3/bin/python /opt/python3/bin/python; do
    if command -v $py &>/dev/null; then
        $py -u genetic_search_parallel.py \
          --fixed 32465539 --fixed 32465539 \
          --fixed 68950538 --fixed 94344242 --fixed 83048208 \
          --fixed 19301729 --fixed 19301729 --fixed 19301729 \
          --fixed 47185546 --fixed 86643777 --fixed 10971759 \
          --fixed-extra 85004150 --fixed-extra 58600555 --fixed-extra 12615446 \
          --main-size 40 --extra-size 15 \
          --population 200 --generations 200 --elite 10 \
          --mutation-rate 0.5 --replace-count 2 --candidate-pool 80 \
          --workers 48 \
          --pool-file digital_bug_pool_py36.pkl \
          --ydk digital_bug_best.ydk
        exit $?
    fi
done

echo "ERROR: Python not found. Please load module first." >&2
exit 1
