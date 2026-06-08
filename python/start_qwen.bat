@echo off
echo Avvio llama.cpp server con Qwen 3.6 35B...
echo Porta: 8080
echo Premi CTRL+C per fermare il server
echo.
echo D:\llama-cpp\llama.cpp\build\bin\Release\llama-server.exe -m "D:\LLMmodel\Qwen3.6-35B-A3B\Qwen3.6-35B-A3B-UD-Q4_K_XL.gguf" -ngl 99 --cpu-moe -c 2048 --host 127.0.0.1 --port 8080
D:\llama-cpp\llama.cpp\build\bin\Release\llama-server.exe -m "D:\LLMmodel\Qwen3.6-35B-A3B\Qwen3.6-35B-A3B-UD-Q4_K_XL.gguf" -ngl 99 --cpu-moe -c 4096 --host 127.0.0.1 --port 8080