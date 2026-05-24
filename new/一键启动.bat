﻿@echo off
chcp 65001 >nul
setlocal EnableDelayedExpansion
title PlantPet 一键启动

:: ============================================================
:: PlantPet 一键启动脚本（优化版）
:: 特性：
::   1. 自动定位项目路径，不依赖硬编码目录名
::   2. 自动检测虚拟环境（.venv / venv / env）
::   3. 无论外层文件夹改成什么名字，都能正常工作
:: ============================================================

echo [PlantPet] 正在初始化...
echo.

:: 获取本脚本所在目录
set "ROOT_DIR=%~dp0"
set "ZIJIE_DIR=%ROOT_DIR%zijie"

if not exist "%ZIJIE_DIR%" (
    echo [错误] 找不到 zijie 目录：%ZIJIE_DIR%
    pause
    exit /b 1
)

:: ---------------------------------------------------------------
:: 自动查找包含 src\desktop\main.py 的项目目录
:: 遍历 zijie 下的一级目录，再遍历其下的二级目录
:: ---------------------------------------------------------------
set "PROJECT_DIR="
for /f "delims=" %%A in ('dir /b /ad "%ZIJIE_DIR%"') do (
    set "L1=%ZIJIE_DIR%\%%A"
    for /f "delims=" %%B in ('dir /b /ad "!L1!"') do (
        if exist "!L1!\%%B\src\desktop\main.py" (
            set "PROJECT_DIR=!L1!\%%B"
            goto :found_project
        )
    )
)
:found_project

if not defined PROJECT_DIR (
    echo [错误] 找不到项目代码目录（应包含 src\desktop\main.py）
    pause
    exit /b 1
)

:: ---------------------------------------------------------------
:: 自动查找虚拟环境（不仅检查文件存在，还验证能否正常执行）
:: ---------------------------------------------------------------
set "PYTHON_EXE="
for %%V in (.venv venv env) do (
    set "CANDIDATE=%ZIJIE_DIR%\%%V\Scripts\python.exe"
    if exist "!CANDIDATE!" (
        "!CANDIDATE!" --version >nul 2>&1
        if !errorlevel! == 0 (
            set "PYTHON_EXE=!CANDIDATE!"
            goto :found_python
        ) else (
            echo [提示] 发现 %%V 但无法启动，跳过...
        )
    )
)
:found_python

if not defined PYTHON_EXE (
    echo [警告] 未找到可用的虚拟环境，尝试使用系统 python...
    set "PYTHON_EXE=python"
)

set "DESKTOP_DIR=%PROJECT_DIR%\src\desktop"
set "MAIN_PY=%DESKTOP_DIR%\main.py"

echo [PlantPet] 项目目录 : %PROJECT_DIR%
echo [PlantPet] Python    : %PYTHON_EXE%
echo [PlantPet] 启动入口 : %MAIN_PY%
echo.

:: 切换到 desktop 目录，确保相对路径正确
cd /d "%DESKTOP_DIR%"

set "PLANT_PET_BASE_URL=http://localhost:5010"
echo [PlantPet] 后端服务  : http://127.0.0.1:5010
echo [PlantPet] 正在启动，请稍候...
echo.

:: 启动主程序（main.py 内部会自动拉起 Flask 后端）
"%PYTHON_EXE%" "%MAIN_PY%"

:: 异常退出提示
if errorlevel 1 (
    echo.
    echo [PlantPet] 程序异常退出，代码: %errorlevel%
    pause
)
