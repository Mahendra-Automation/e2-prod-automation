& {
    Import-Module 'C:\Users\Mahendra\Documents\WindowsPowerShell\Modules\ExchangeOnlineManagement\3.11.1\ExchangeOnlineManagement.psd1' -ErrorAction Stop
    $admin = Read-Host 'Enter your Exchange Online admin email address'
    Connect-ExchangeOnline -UserPrincipalName $admin -DisableWAM -ShowBanner:$false -ErrorAction Stop

    Test-ServicePrincipalAuthorization `
      -Identity '35905190-af6e-4139-ac35-1fa1c361c76b' `
      -Resource 'sanjaysanjay@idrivesoftware827.onmicrosoft.com' `
      -ErrorAction Stop |
      Format-Table RoleName, GrantedPermissions, InScope -AutoSize
}