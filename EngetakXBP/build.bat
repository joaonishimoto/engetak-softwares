@echo off
setlocal
pushd "%~dp0"

py -c "import sys; sys.path.insert(0, 'shared'); from profile_runtime import get_profile; assert get_profile()['suite'] == 'EngetakXBP'; print('Perfil XBP validado.')"
if errorlevel 1 goto failed

py -m pytest -q
if errorlevel 1 goto failed

py -m PyInstaller --noconfirm --clean EngetakXBP.spec
if errorlevel 1 goto failed

echo Build concluido: dist\EngetakXBP.exe
popd
exit /b 0

:failed
echo Build interrompido. Verifique o perfil assinado, os testes e as dependencias.
popd
exit /b 1