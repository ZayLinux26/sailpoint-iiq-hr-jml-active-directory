<#
  01-new-iiq01-vm.ps1
  Run on CALAB-HOST01 in an elevated PowerShell window.
  Creates IIQ01 (RHEL 9) for SailPoint IdentityIQ 8.2 + MySQL 8 on the LabNAT switch.
  IIQ01 = 192.168.50.50 / iiq01.meridian.lab
#>
$Name = 'IIQ01'
$Vhd  = "V:\Hyper-V\VHDs\$Name.vhdx"
$Iso  = 'V:\ISO\rhel-9.9-x86_64-dvd.iso'

if (-not (Test-Path $Iso)) { throw "RHEL ISO not found at $Iso" }
if (Get-VM -Name $Name -ErrorAction SilentlyContinue) { throw "$Name already exists" }

# 1. What is running and how much RAM the host has left
Get-VM | Sort-Object Name | Format-Table Name, State, @{n='RAM_GB';e={[math]::Round($_.MemoryAssigned/1GB,1)}} -AutoSize
"Host free RAM before: {0} GB" -f [math]::Round((Get-CimInstance Win32_OperatingSystem).FreePhysicalMemory/1MB,1)

# 2. DR Vault and PSM are not needed for Repo 4. A clean guest shutdown frees 16 GB.
#    (DR replication catches up when DRVAULT01 starts again.)
Save-VM -Name DRVAULT01   # hardened Vault: no shutdown integration service, so save state (never hard power off)
Stop-VM -Name PSM01

# 3. Build the VM: Gen2, 12 GB static, 4 vCPU, 120 GB disk
New-VM -Name $Name -Generation 2 -MemoryStartupBytes 12GB -NewVHDPath $Vhd -NewVHDSizeBytes 120GB `
       -SwitchName 'LabNAT' -Path 'V:\Hyper-V\VMs' | Out-Null
Set-VM -Name $Name -ProcessorCount 4 -StaticMemory -AutomaticCheckpointsEnabled $false
Set-VMFirmware -VMName $Name -SecureBootTemplate MicrosoftUEFICertificateAuthority
Add-VMDvdDrive -VMName $Name -Path $Iso
Set-VMFirmware -VMName $Name -FirstBootDevice (Get-VMDvdDrive -VMName $Name)

"Host free RAM after: {0} GB" -f [math]::Round((Get-CimInstance Win32_OperatingSystem).FreePhysicalMemory/1MB,1)
Get-VM $Name | Format-List Name, State, ProcessorCount, @{n='RAM_GB';e={$_.MemoryStartup/1GB}}, Path

Start-VM -Name $Name
vmconnect.exe localhost $Name
