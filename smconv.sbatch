#!/bin/bash
#SBATCH --job-name=smconv
#SBATCH --partition=cpu
#SBATCH --cpus-per-task=48
#SBATCH --time=00:20:00
#SBATCH --mem=32G
#SBATCH --output=smconv_%j.out
cd ~/semcov
~/miniconda3/bin/python -X utf8 -m script_model.cli convert --zip script.zip --db script_model/_out/v2.sqlite3 --workers 48
~/miniconda3/bin/python -X utf8 -m script_model.cli convert-report --zip script.zip --db script_model/_out/v2.sqlite3
