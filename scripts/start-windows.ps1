$ImageName = "pm-app"
$ContainerName = "pm-app"

docker build -t $ImageName .
docker rm -f $ContainerName 2>$null | Out-Null
docker run -d --name $ContainerName -p 8000:8000 --env-file .env $ImageName
