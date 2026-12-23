$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName System.Runtime.WindowsRuntime
$type = [Windows.Media.SpeechSynthesis.SpeechSynthesizer,Windows.Media.SpeechSynthesis,ContentType=WindowsRuntime]
[Console]::InputEncoding = [System.Text.Encoding]::UTF8
$text = [Console]::In.ReadToEnd().TrimStart([char]0xFEFF)
$engine = $type::new()
try {
    $voice = $type::AllVoices | Where-Object Language -eq 'ru-RU' | Select-Object -First 1
    if (!$voice) { throw 'Russian Windows speech voice is missing.' }
    $engine.Voice = $voice
    $operation = $engine.SynthesizeTextToStreamAsync($text)
    $asTask = [System.WindowsRuntimeSystemExtensions].GetMethods() | Where-Object {
        $_.Name -eq 'AsTask' -and $_.IsGenericMethod -and $_.GetParameters().Length -eq 1 -and
        $_.GetParameters()[0].ParameterType.Name -eq 'IAsyncOperation`1'
    } | Select-Object -First 1
    $streamType = [Windows.Media.SpeechSynthesis.SpeechSynthesisStream,Windows.Media.SpeechSynthesis,ContentType=WindowsRuntime]
    $task = $asTask.MakeGenericMethod($streamType).Invoke($null, @($operation))
    $task.GetAwaiter().GetResult() | Out-Null
    $stream = [System.IO.WindowsRuntimeStreamExtensions]::AsStreamForRead($task.Result)
    try { $stream.CopyTo([Console]::OpenStandardOutput()) } finally { $stream.Dispose() }
} finally {
    $engine.Dispose()
}
