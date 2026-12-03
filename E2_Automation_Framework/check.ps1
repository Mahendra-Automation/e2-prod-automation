$endpoint = 'https://s3.us-west-1.idrivee2.com'
$bucket = 'e2-us-west-1-20261202061105-d15041b5a1'
$key = 'retention/6169526c7c8b4d07adf7c21fb5b8348e'
$s3Options = @('--endpoint-url', $endpoint, '--region', 'us-west-1')

$credentialsPath = Join-Path $PSScriptRoot 'config/region_credentials.json'
$credentials = (Get-Content -LiteralPath $credentialsPath -Raw -ErrorAction Stop |
    ConvertFrom-Json -ErrorAction Stop).Oregon
if ($null -eq $credentials -or
    [string]::IsNullOrWhiteSpace($credentials.accesskey) -or
    [string]::IsNullOrWhiteSpace($credentials.'secret key')) {
    throw "Oregon access key and secret key are required in $credentialsPath."
}

$awsSettings = [ordered]@{
    AWS_ACCESS_KEY_ID = $credentials.accesskey
    AWS_SECRET_ACCESS_KEY = $credentials.'secret key'
    AWS_SESSION_TOKEN = $null
    AWS_SECURITY_TOKEN = $null
    AWS_PROFILE = $null
    AWS_DEFAULT_PROFILE = $null
}
$previousSettings = @{}
foreach ($name in $awsSettings.Keys) {
    $previousSettings[$name] = [Environment]::GetEnvironmentVariable($name, 'Process')
}

try {
    foreach ($name in $awsSettings.Keys) {
        [Environment]::SetEnvironmentVariable($name, $awsSettings[$name], 'Process')
    }

    $version = aws s3api head-object --bucket $bucket --key $key --query VersionId --output text @s3Options
    $headSucceeded = $?
    if (!$headSucceeded -or !$version -or $version -in @('None', 'null')) {
        throw "HeadObject did not return the Oregon test object's version ID. See the AWS CLI response above."
    }

    $until = [DateTime]::UtcNow.AddMinutes(5).ToString('yyyy-MM-ddTHH:mm:ssZ')
    aws s3api put-object-retention --bucket $bucket --key $key --version-id $version --retention "Mode=GOVERNANCE,RetainUntilDate=$until" @s3Options
    $retentionSucceeded = $?
    if (!$retentionSucceeded) {
        throw "PutObjectRetention failed. See the AWS CLI response above."
    }
    'PutObjectRetention succeeded (exit 0).'
}
finally {
    foreach ($name in $awsSettings.Keys) {
        [Environment]::SetEnvironmentVariable($name, $previousSettings[$name], 'Process')
    }
}
