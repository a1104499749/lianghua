Get-ChildItem -Path 'i:\Project\lianghua\backend' -Recurse -Filter '*.py' |
    Where-Object { $_.FullName -match '\\core\\|\\strategies\\|\\factors\\|\\risk\\|\\alerts\\|\\detectors\\|\\research\\' } |
    Select-Object FullName, Length |
    Format-Table -AutoSize
