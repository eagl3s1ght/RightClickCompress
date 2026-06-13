# PowerShell script to process, compress, and rename video files with proper metadata
# Requires: FFmpeg

# Function to ensure FFmpeg is installed
function Ensure-FFmpeg {
    Write-Host "Checking for FFmpeg installation..."
    if (-not (Get-Command ffmpeg -ErrorAction SilentlyContinue)) {
        Write-Host "Installing FFmpeg via Chocolatey..."
        choco install ffmpeg -y
    } else {
        Write-Host "FFmpeg is already installed."
    }
}

# Function to format duration nicely
function Format-Duration {
    param (
        [TimeSpan]$duration
    )
    
    if ($duration.TotalHours -ge 1) {
        return "{0:0}h{1:00}m" -f [math]::Floor($duration.TotalHours), $duration.Minutes
    } else {
        return "{0}min" -f [math]::Max(1, [math]::Round($duration.TotalMinutes))
    }
}

# Function to get video info using FFmpeg
function Get-VideoInfo {
    param (
        [string]$videoPath
    )

    Write-Host "Getting video info for: $videoPath"
    try {
        # Use more detailed ffprobe output to ensure we get duration
        $ffprobeOutput = ffprobe -v quiet -select_streams v:0 -show_entries format=duration,bit_rate -show_entries stream=width,height -of json $videoPath | ConvertFrom-Json

        $duration = if ($ffprobeOutput.format.duration -and [double]::TryParse($ffprobeOutput.format.duration, [ref]$null)) {
            [TimeSpan]::FromSeconds([double]$ffprobeOutput.format.duration)
        } else {
            # Fallback to calculating duration from frames and framerate
            $framesOutput = ffprobe -v error -select_streams v:0 -count_packets -show_entries stream=nb_read_packets -of csv=p=0 $videoPath
            $framerateOutput = ffprobe -v error -select_streams v:0 -show_entries stream=r_frame_rate -of csv=p=0 $videoPath
            
            if ([int]::TryParse($framesOutput, [ref]$null) -and $framerateOutput -match "(\d+)/(\d+)") {
                $frames = [int]$framesOutput
                $fps = [double]$Matches[1] / [double]$Matches[2]
                [TimeSpan]::FromSeconds($frames / $fps)
            } else {
                Write-Warning "Could not determine duration for $videoPath using any method"
                [TimeSpan]::Zero
            }
        }

        $bitrate = if ($ffprobeOutput.format.bit_rate -and [int]::TryParse($ffprobeOutput.format.bit_rate, [ref]$null)) {
            [int]($ffprobeOutput.format.bit_rate)
        } else {
            # Fallback to calculating bitrate from file size and duration
            $fileSize = (Get-Item $videoPath).Length
            [int]($fileSize * 8 / $duration.TotalSeconds)
        }

        $width = $ffprobeOutput.streams[0].width
        $height = $ffprobeOutput.streams[0].height
        $resolution = if ($width -and $height) {
            "${width}x${height}"
        } else {
            Write-Warning "Could not determine resolution for $videoPath"
            "unknown"
        }

        Write-Host "Video info: Duration=$duration, Bitrate=$bitrate, Resolution=$resolution"
        return @{
            Duration = $duration
            Bitrate = $bitrate
            Resolution = $resolution
            Size = (Get-Item $videoPath).Length
        }
    } catch {
        Write-Error "Error getting video info for $videoPath : $_"
        return $null
    }
}

# Function to compress video
function Compress-Video {
    param (
        [string]$inputPath,
        [string]$outputPath,
        [int]$originalBitrate,
        [switch]$previewOnly,
        [ValidateRange(1,5)]
        [int]$compressionLevel = 3
    )

    Write-Host "Calculating compression settings for level $compressionLevel..."
    
    # Calculate target bitrate based on compression level
    $compressionFactors = @{
        1 = 0.9  # Light compression
        2 = 0.8  # Moderate compression
        3 = 0.7  # Default compression
        4 = 0.6  # High compression
        5 = 0.5  # Maximum compression
    }

    $factor = $compressionFactors[$compressionLevel]
    Write-Host "Using compression factor: $factor"
    
    # Calculate target bitrate with minimum threshold
    $minimumBitrate = 800000 # 800kbps minimum
    $targetBitrate = if ($originalBitrate -gt 1500000) { 
        [math]::Max($minimumBitrate, [int]($originalBitrate * $factor))
    } else { 
        $originalBitrate 
    }
    
    Write-Host "Target bitrate calculated: $([math]::Round($targetBitrate / 1000))kbps"
    
    if ($previewOnly) {
        Write-Host "Preview mode - calculating estimated size..."
        return @{
            TargetBitrate = $targetBitrate
            EstimatedSize = [math]::Round(($targetBitrate / 8 * (Get-VideoInfo $inputPath).Duration.TotalSeconds) / 1MB, 2)
            CompressionLevel = $compressionLevel
            Factor = $factor
        }
    }

    Write-Host "Starting FFmpeg compression..."
    Write-Host "Input: $inputPath"
    Write-Host "Output: $outputPath"
    
    # Use high quality compression settings with progress output
    ffmpeg -i $inputPath `
           -c:v libx264 `
           -preset slow `
           -b:v $targetBitrate `
           -maxrate ($targetBitrate * 1.5) `
           -bufsize ($targetBitrate * 2) `
           -c:a aac `
           -b:a 128k `
           -movflags +faststart `
           -y `
           -stats `
           -progress pipe:1 `
           $outputPath
}

# Main processing
Write-Host "Script started at $(Get-Date)"
$sourceFolder = $PWD.Path
Write-Host "Source folder: $sourceFolder"

$dateStr = (Get-Date).ToString("yyyy-MM-dd")
$outputFolder = Join-Path $sourceFolder "compressed_$dateStr"
Write-Host "Output folder will be: $outputFolder"

$compressionSummary = @()

# Create output folder if it doesn't exist
if (-not (Test-Path $outputFolder)) {
    Write-Host "Creating output folder: $outputFolder"
    New-Item -ItemType Directory -Path $outputFolder | Out-Null
}

# Ensure we have FFmpeg
Ensure-FFmpeg

# Get all video files
Write-Host "Scanning for video files..."
$videoFiles = Get-ChildItem -Path $sourceFolder -Filter "*.mp4"
Write-Host "Found $($videoFiles.Count) video files"

# Set compression level to maximum (5) for highest compression
$compressionLevel = 5
Write-Host "Using compression level $compressionLevel (maximum compression - 50% of original bitrate)"

# Preview compression for all files first
Write-Host "`nCompression Preview:`n------------------------"
foreach ($video in $videoFiles) {
    $videoInfo = Get-VideoInfo $video.FullName
    if (-not $videoInfo) { continue }

    $preview = Compress-Video -inputPath $video.FullName -outputPath $null -originalBitrate $videoInfo.Bitrate -previewOnly -compressionLevel $compressionLevel
    $originalSizeMB = [math]::Round($videoInfo.Size / 1MB, 2)
    $compressionRatio = [math]::Round(($preview.EstimatedSize / $originalSizeMB) * 100, 1)
    
    Write-Host ("`nFile: {0}" -f $video.Name)
    Write-Host ("Original Size: {0:N2} MB" -f $originalSizeMB)
    Write-Host ("Estimated Size: {0:N2} MB" -f $preview.EstimatedSize)
    Write-Host ("Compression Ratio: {0:N1}%" -f $compressionRatio)
    Write-Host ("Original Bitrate: {0:N0} kbps" -f ($videoInfo.Bitrate / 1000))
    Write-Host ("Target Bitrate: {0:N0} kbps" -f ($preview.TargetBitrate / 1000))
}

# Process each video (no confirmation needed)
Write-Host "`nStarting compression...`n"
foreach ($video in $videoFiles) {
    Write-Host "Processing $($video.Name)..."

    # Get video info
    $videoInfo = Get-VideoInfo $video.FullName
    if (-not $videoInfo) { continue }

    # Generate descriptive filename
    $durationStr = Format-Duration $videoInfo.Duration
    $resolution = $videoInfo.Resolution
    $partMatch = if ($video.Name -match "VTS_(\d+)_(\d+)") {
        "Part$($Matches[1])_$($Matches[2])"
    } else {
        "Part1"
    }

    $newFileName = "Baby_Video_{0}_{1}_{2}.mp4" -f $durationStr, $resolution, $partMatch

    # Output path
    $outputPath = Join-Path $outputFolder $newFileName

    # Compress video
    Write-Host "Compressing to $newFileName..."
    Write-Host "Original bitrate: $([math]::Round($videoInfo.Bitrate / 1000))kbps"
    Compress-Video -inputPath $video.FullName -outputPath $outputPath -originalBitrate $videoInfo.Bitrate -compressionLevel $compressionLevel

    # Set creation time and last write time to match original
    $originalFile = Get-Item $video.FullName
    $newFile = Get-Item $outputPath
    $newFile.CreationTime = $originalFile.CreationTime
    $newFile.LastWriteTime = $originalFile.LastWriteTime

    # Add to summary
    $compressedInfo = Get-VideoInfo $outputPath
    $compressionSummary += [PSCustomObject]@{
        OriginalFile = $video.Name
        NewFile = $newFileName
        OriginalSize = [math]::Round($videoInfo.Size / 1MB, 2)
        CompressedSize = [math]::Round($compressedInfo.Size / 1MB, 2)
        CompressionRatio = [math]::Round(($compressedInfo.Size / $videoInfo.Size) * 100, 1)
        OriginalBitrate = [math]::Round($videoInfo.Bitrate / 1000)
        NewBitrate = [math]::Round($compressedInfo.Bitrate / 1000)
    }

    Write-Host "Completed processing $($video.Name) -> $newFileName"
    Write-Host "----------------------------------------"
}

# Display final summary
Write-Host "`nCompression Summary:"
Write-Host "==================="
$compressionSummary | Format-Table -AutoSize -Property @(
    @{Label="Original File"; Expression={$_.OriginalFile}},
    @{Label="New File"; Expression={$_.NewFile}},
    @{Label="Original (MB)"; Expression={$_.OriginalSize}},
    @{Label="Compressed (MB)"; Expression={$_.CompressedSize}},
    @{Label="Ratio (%)"; Expression={$_.CompressionRatio}},
    @{Label="Original Bitrate"; Expression={"$($_.OriginalBitrate)kbps"}},
    @{Label="New Bitrate"; Expression={"$($_.NewBitrate)kbps"}}
)

$totalOriginalSize = ($compressionSummary | Measure-Object -Property OriginalSize -Sum).Sum
$totalCompressedSize = ($compressionSummary | Measure-Object -Property CompressedSize -Sum).Sum
$totalSavings = [math]::Round(($totalOriginalSize - $totalCompressedSize), 2)
$overallRatio = [math]::Round(($totalCompressedSize / $totalOriginalSize) * 100, 1)

Write-Host "`nOverall Statistics:"
Write-Host "Total Original Size: $totalOriginalSize MB"
Write-Host "Total Compressed Size: $totalCompressedSize MB"
Write-Host "Total Space Saved: $totalSavings MB"
Write-Host "Overall Compression Ratio: $overallRatio%"
Write-Host "`nAll videos processed. Check the 'compressed' folder for results." 