$ContainerName = "pm-app"

docker rm -f $ContainerName 2>$null | Out-Null
