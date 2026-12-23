# Áudio e montagem com recursos do próprio Windows, sem instalar ffmpeg.
param([string]$Acao, [string]$Entrada, [string]$Saida, [string]$Audio)
$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName System.Runtime.WindowsRuntime
$null = [Windows.Storage.StorageFile, Windows.Storage, ContentType = WindowsRuntime]
$null = [Windows.Media.Editing.MediaComposition, Windows.Media.Editing, ContentType = WindowsRuntime]
$null = [Windows.Media.Editing.BackgroundAudioTrack, Windows.Media.Editing, ContentType = WindowsRuntime]
$null = [Windows.Media.Transcoding.MediaTranscoder, Windows.Media.Transcoding, ContentType = WindowsRuntime]
$null = [Windows.Media.Transcoding.PrepareTranscodeResult, Windows.Media.Transcoding, ContentType = WindowsRuntime]
$null = [Windows.Media.Transcoding.TranscodeFailureReason, Windows.Media.Transcoding, ContentType = WindowsRuntime]
$null = [Windows.Media.MediaProperties.MediaEncodingProfile, Windows.Media.MediaProperties, ContentType = WindowsRuntime]
$ext = [System.WindowsRuntimeSystemExtensions].GetMethods() | Where-Object { $_.Name -eq 'AsTask' -and $_.GetParameters().Count -eq 1 }
function Wait-Op($op, $tipo) {
    $m = ($ext | Where-Object { $_.GetParameters()[0].ParameterType.Name -eq 'IAsyncOperation`1' })[0].MakeGenericMethod($tipo)
    $m.Invoke($null, @($op)).GetAwaiter().GetResult()
}
function Wait-Prog($op, $tipo) {
    $m = ($ext | Where-Object { $_.GetParameters()[0].ParameterType.Name -eq 'IAsyncOperationWithProgress`2' })[0].MakeGenericMethod($tipo, [double])
    $m.Invoke($null, @($op)).GetAwaiter().GetResult()
}
function Wait-Act($op) {
    $m = ($ext | Where-Object { $_.GetParameters()[0].ParameterType.Name -eq 'IAsyncActionWithProgress`1' })[0].MakeGenericMethod([double])
    $m.Invoke($null, @($op)).GetAwaiter().GetResult()
}
function Get-Arq($p) { Wait-Op ([Windows.Storage.StorageFile]::GetFileFromPathAsync((Resolve-Path $p).Path)) ([Windows.Storage.StorageFile]) }
function New-Arq($p) { [IO.File]::WriteAllBytes($p, @()); Get-Arq $p }

if ($Acao -eq 'falar') {
    Add-Type -AssemblyName System.Speech
    $s = New-Object System.Speech.Synthesis.SpeechSynthesizer
    $s.SelectVoice('Microsoft Maria Desktop')
    $s.SetOutputToWaveFile($Saida)
    $s.Speak([IO.File]::ReadAllText($Entrada, [Text.Encoding]::UTF8))
    $s.Dispose()
}
elseif ($Acao -eq 'converter') {
    $perfil = [Windows.Media.MediaProperties.MediaEncodingProfile]::CreateWav('High')
    $prep = Wait-Op ((New-Object Windows.Media.Transcoding.MediaTranscoder).PrepareFileTranscodeAsync((Get-Arq $Entrada), (New-Arq $Saida), $perfil)) ([Windows.Media.Transcoding.PrepareTranscodeResult])
    if (-not $prep.CanTranscode) { throw "Não foi possível converter $Entrada : $($prep.FailureReason)" }
    Wait-Act ($prep.TranscodeAsync())
}
elseif ($Acao -eq 'juntar') {
    $clip = Wait-Op ([Windows.Media.Editing.MediaClip]::CreateFromFileAsync((Get-Arq $Entrada))) ([Windows.Media.Editing.MediaClip])
    $faixa = Wait-Op ([Windows.Media.Editing.BackgroundAudioTrack]::CreateFromFileAsync((Get-Arq $Audio))) ([Windows.Media.Editing.BackgroundAudioTrack])
    $comp = New-Object Windows.Media.Editing.MediaComposition
    # No PowerShell 5.1 estas listas são objetos COM sem o método Add visível; a chamada vai pela interface.
    $null = [System.Collections.Generic.ICollection[Windows.Media.Editing.MediaClip]].GetMethod('Add').Invoke($comp.Clips, @($clip))
    $null = [System.Collections.Generic.ICollection[Windows.Media.Editing.BackgroundAudioTrack]].GetMethod('Add').Invoke($comp.BackgroundAudioTracks, @($faixa))
    $perfil = [Windows.Media.MediaProperties.MediaEncodingProfile]::CreateMp4('HD1080p')
    $perfil.Video.Width = 1080; $perfil.Video.Height = 1350; $perfil.Video.Bitrate = 8000000
    $perfil.Video.FrameRate.Numerator = 30; $perfil.Video.FrameRate.Denominator = 1
    $r = Wait-Prog ($comp.RenderToFileAsync((New-Arq $Saida), 'Precise', $perfil)) ([Windows.Media.Transcoding.TranscodeFailureReason])
    if ("$r" -ne 'None') { throw "Falha na montagem: $r" }
}
