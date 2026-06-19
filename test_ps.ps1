function Write-Log {
    param([string]$Message, [string]$Level = "INFO")
    Write-Host "$Level`: $Message"
}

$argString = "--port 5024"
Write-Log -Message "Launching: start.py $argString" -Level INFO
