$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName System.Windows.Forms
Add-Type -AssemblyName System.Drawing
[Windows.Forms.Application]::EnableVisualStyles()
$form = New-Object Windows.Forms.Form
$form.Text = 'CHROMA Setup'
$form.ClientSize = New-Object Drawing.Size(500,250)
$form.StartPosition = 'CenterScreen'
$form.FormBorderStyle = 'FixedDialog'
$form.MaximizeBox = $false
$form.Font = New-Object Drawing.Font('Segoe UI',10)
$label = New-Object Windows.Forms.Label
$label.SetBounds(24,22,450,92)
$label.Text = "Install CHROMA for DaVinci Resolve`r`n`r`nClose Resolve first. Setup includes 9 OpenFX effects, the DCTL catalogue, presets, Python tools and the illustrated guide."
$check = New-Object Windows.Forms.CheckBox
$check.SetBounds(24,115,452,32)
$check.Text = 'Include OpenFX for all users (administrator required)'
$check.Checked = $true
$bar = New-Object Windows.Forms.ProgressBar
$bar.SetBounds(24,154,452,10)
$install = New-Object Windows.Forms.Button
$install.SetBounds(362,188,114,36)
$install.Text = 'Install'
$cancel = New-Object Windows.Forms.Button
$cancel.SetBounds(240,188,110,36)
$cancel.Text = 'Cancel'
$cancel.Add_Click({ $form.Close() })
$install.Add_Click({
    $form.ControlBox = $false
    $install.Enabled = $cancel.Enabled = $check.Enabled = $false
    $bar.Style = 'Marquee'
    $label.Text = 'Installing CHROMA and verifying files...'
    try {
        $arguments = '-NoProfile -ExecutionPolicy Bypass -File "' + (Join-Path $PSScriptRoot 'install.ps1') + '"'
        if (!$check.Checked) { $arguments += ' -User' }
        $job = Start-Process "$PSHOME\powershell.exe" -ArgumentList $arguments -WindowStyle Hidden -PassThru
        while (!$job.WaitForExit(100)) { [Windows.Forms.Application]::DoEvents() }
        if ($job.ExitCode -ne 0) { throw "Setup stopped (code $($job.ExitCode)). Check permissions and run install.cmd for details." }
        $bar.Value = 100
        $label.Text = "Installation complete. Restart Resolve, then choose Project Settings > Colour Management > Refresh LUTs."
        $install.Visible = $false
        $cancel.Text = 'Finish'
    } catch {
        $label.Text = $_.Exception.Message
        $install.Enabled = $check.Enabled = $true
    } finally {
        $bar.Style = 'Blocks'
        $form.ControlBox = $cancel.Enabled = $true
    }
})
$form.Controls.AddRange(@($label,$check,$bar,$install,$cancel))
[void]$form.ShowDialog()
