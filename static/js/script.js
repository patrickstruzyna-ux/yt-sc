// YouTube Video Segmenter - Client-side JavaScript

document.addEventListener('DOMContentLoaded', () => {
    // DOM Elements
    const youtubeForm = document.getElementById('youtube-form');
    const youtubeUrlInput = document.getElementById('youtube-url');
    const processBtn = document.getElementById('process-btn');
    const progressSection = document.getElementById('progress-section');
    const progressBar = document.getElementById('progress-bar');
    const statusMessage = document.getElementById('status-message');
    const resultsSection = document.getElementById('results-section');
    const segmentsTableBody = document.getElementById('segments-table-body');
    const downloadAllBtn = document.getElementById('download-all-btn');
    const cleanupBtn = document.getElementById('cleanup-btn');
    const newVideoBtn = document.getElementById('new-video-btn');
    const uploadVideoBtn = document.getElementById('upload-video-btn');
    const uploadForm = document.getElementById('upload-form');
    const uploadSubmitBtn = document.getElementById('upload-submit-btn');
    const videoFileInput = document.getElementById('video-file');
    const uploadProgressContainer = document.getElementById('upload-progress-container');
    const uploadProgressBar = document.getElementById('upload-progress-bar');
    const uploadStatus = document.getElementById('upload-status');
    const alertContainer = document.getElementById('alert-container');
    
    // Direct upload elements
    const directUploadForm = document.getElementById('direct-upload-form');
    const directVideoFileInput = document.getElementById('direct-video-file');
    const directTranscriptFileInput = document.getElementById('direct-transcript-file');
    const directUploadBtn = document.getElementById('direct-upload-btn');
    const directUploadProgressContainer = document.getElementById('direct-upload-progress-container');
    const directUploadProgressBar = document.getElementById('direct-upload-progress-bar');
    const directUploadStatus = document.getElementById('direct-upload-status');

    // Session ID to track the current processing job
    let currentSessionId = null;
    let segmentsInfo = [];

    // Function to show an alert
    function showAlert(message, type = 'danger') {
        const alertHtml = `
            <div class="alert alert-${type} alert-dismissible fade show" role="alert">
                ${message}
                <button type="button" class="btn-close" data-bs-dismiss="alert" aria-label="Close"></button>
            </div>
        `;
        alertContainer.innerHTML = alertHtml;
    }

    // Function to update progress
    function updateProgress(percent, message) {
        progressBar.style.width = `${percent}%`;
        progressBar.setAttribute('aria-valuenow', percent);
        statusMessage.textContent = message;
    }

    // Function to format time (seconds to MM:SS format)
    function formatTime(seconds) {
        const minutes = Math.floor(seconds / 60);
        const remainingSeconds = Math.floor(seconds % 60);
        return `${minutes}:${remainingSeconds.toString().padStart(2, '0')}`;
    }

    // Function to display segments in the table
    function displaySegments(segmentsInfo, videoDownloaded) {
        const container = document.getElementById('segments-container');
        container.innerHTML = ''; // Clear existing content
        
        // We only have one segment now
        const segment = segmentsInfo[0];
        
        const segmentElement = document.createElement('div');
        segmentElement.className = 'segment-item p-3 border rounded mb-3';
        
        const timeInfo = `${Math.floor(segment.start_time)}s - ${Math.floor(segment.end_time)}s`;
        
        segmentElement.innerHTML = `
            <p class="mb-2"><strong>Timestamp:</strong> ${timeInfo}</p>
            <p class="mb-2"><strong>Text:</strong> ${segment.text}</p>
            ${videoDownloaded ? `
                <button class="btn btn-primary download-btn" data-filename="${segment.filename}">
                    <i class="fas fa-download me-1"></i> Download Segment
                </button>
            ` : `
                <div class="alert alert-info">
                    Video download failed. Please upload your own video to extract this segment.
                </div>
            `}
        `;
        
        container.appendChild(segmentElement);
        
        // Add event listener to download button if video was downloaded
        if (videoDownloaded) {
            const downloadBtn = segmentElement.querySelector('.download-btn');
            downloadBtn.addEventListener('click', (e) => {
                const filename = e.currentTarget.getAttribute('data-filename');
                downloadSegment(filename);
            });
        }
    }

    // Function to download a segment
    function downloadSegment(filename) {
        if (!currentSessionId) {
            showAlert('No active session found. Please process a new video.');
            return;
        }

        window.location.href = `/download/${currentSessionId}/${filename}`;
    }

    // Function to download all segments
    function downloadAllSegments() {
        if (!currentSessionId || segmentsInfo.length === 0) {
            showAlert('No segments available for download.');
            return;
        }

        // Delay between downloads to prevent browser from blocking multiple downloads
        segmentsInfo.forEach((segment, index) => {
            setTimeout(() => {
                downloadSegment(segment.filename);
            }, index * 500); // 500ms delay between downloads
        });
    }

    // Function to clean up
    function cleanup() {
        if (!currentSessionId) {
            return;
        }

        fetch('/cleanup', {
            method: 'POST',
            headers: {
                'Content-Type': 'application/x-www-form-urlencoded',
            },
            body: 'cleanup_output=true'
        })
        .then(response => response.json())
        .then(data => {
            if (data.status === 'success') {
                resetUI();
            } else {
                showAlert(`Cleanup failed: ${data.message}`);
            }
        })
        .catch(error => {
            console.error('Error during cleanup:', error);
            showAlert('An error occurred during cleanup.');
        });
    }

    // Function to reset the UI
    function resetUI() {
        youtubeUrlInput.value = '';
        progressBar.style.width = '0%';
        progressSection.classList.add('d-none');
        resultsSection.classList.add('d-none');
        segmentsTableBody.innerHTML = '';
        currentSessionId = null;
        segmentsInfo = [];
        
        // Reset direct upload form
        if (directUploadForm) {
            directUploadForm.reset();
        }
        if (directUploadProgressContainer) {
            directUploadProgressContainer.classList.add('d-none');
        }
        if (directUploadStatus) {
            directUploadStatus.classList.add('d-none');
        }
        if (directUploadBtn) {
            directUploadBtn.disabled = false;
            directUploadBtn.innerHTML = '<i class="fas fa-upload me-1"></i> Video hochladen und verarbeiten';
        }
    }

    // Process YouTube URL form submission
    youtubeForm.addEventListener('submit', (e) => {
        e.preventDefault();
        
        const youtubeUrl = youtubeUrlInput.value.trim();
        if (!youtubeUrl) {
            showAlert('Please enter a valid YouTube URL.');
            return;
        }

        // Disable the form and show progress
        processBtn.disabled = true;
        processBtn.innerHTML = '<span class="spinner-border spinner-border-sm me-2"></span>Processing...';
        progressSection.classList.remove('d-none');
        resultsSection.classList.add('d-none');
        updateProgress(10, 'Initializing...');

        // Send the request to process the YouTube URL
        const formData = new FormData();
        formData.append('youtube_url', youtubeUrl);

        fetch('/process', {
            method: 'POST',
            body: formData
        })
        .then(response => response.json())
        .then(data => {
            if (data.status === 'success') {
                // Update progress
                updateProgress(100, 'Processing complete!');
                
                // Save session ID and segments info
                currentSessionId = data.session_id;
                segmentsInfo = data.segments_info;
                
                // Display results with download buttons
                displaySegments(segmentsInfo, true);
                resultsSection.classList.remove('d-none');
                
                // Show success message
                showAlert('Video processed successfully! You can now download the segments.', 'success');
                
                // Hide upload button
                if (uploadVideoBtn) {
                    uploadVideoBtn.classList.add('d-none');
                }
            } 
            else if (data.status === 'download_failed') {
                // Update progress
                updateProgress(100, 'Transkript-Verarbeitung abgeschlossen!');
                
                // Save session ID and segments info
                currentSessionId = data.session_id;
                segmentsInfo = data.segments_info;
                
                // Display transcript-only results (no download buttons)
                displaySegments(segmentsInfo, false);
                resultsSection.classList.remove('d-none');
                
                // Show partial success message
                showAlert(data.message, 'warning');
                
                // Show upload button
                if (uploadVideoBtn) {
                    uploadVideoBtn.classList.remove('d-none');
                }
                
                // Also show a more specific alert explaining the issue
                setTimeout(() => {
                    showAlert('YouTube blockiert den Video-Download. Du kannst stattdessen dein eigenes Video hochladen, indem du auf den grünen "Video hochladen"-Button klickst.', 'info');
                }, 1000);
            }
            else if (data.status === 'partial_success') {
                // Update progress
                updateProgress(100, 'Transcript processing complete!');
                
                // Save session ID and segments info
                currentSessionId = data.session_id;
                segmentsInfo = data.segments_info;
                
                // Display transcript-only results (no download buttons)
                displaySegments(segmentsInfo, false);
                resultsSection.classList.remove('d-none');
                
                // Show partial success message
                showAlert(data.message, 'warning');
                
                // Hide upload button
                if (uploadVideoBtn) {
                    uploadVideoBtn.classList.add('d-none');
                }
            }
            else {
                // Show error
                updateProgress(0, 'Processing failed.');
                showAlert(`Error: ${data.message}`);
            }
        })
        .catch(error => {
            console.error('Error processing video:', error);
            updateProgress(0, 'Verarbeitung fehlgeschlagen.');
            showAlert('Ein Fehler ist bei der Verarbeitung aufgetreten. YouTube blockiert wahrscheinlich den Download. Überprüfe die URL und versuche es erneut.', 'danger');
        })
        .finally(() => {
            // Re-enable the form
            processBtn.disabled = false;
            processBtn.innerHTML = '<i class="fas fa-play me-1"></i> Process Video';
        });
    });

    // Download all segments button
    downloadAllBtn.addEventListener('click', downloadAllSegments);

    // Cleanup button
    cleanupBtn.addEventListener('click', cleanup);

    // Process new video button
    newVideoBtn.addEventListener('click', resetUI);

    // Validate YouTube URL on input
    youtubeUrlInput.addEventListener('input', () => {
        const youtubeUrl = youtubeUrlInput.value.trim();
        const youtubeRegex = /^(https?:\/\/)?(www\.)?(youtube\.com|youtu\.?be)\/.+$/;
        
        if (youtubeUrl && !youtubeRegex.test(youtubeUrl)) {
            youtubeUrlInput.setCustomValidity('Please enter a valid YouTube URL.');
        } else {
            youtubeUrlInput.setCustomValidity('');
        }
    });

    // Handle video upload (after YouTube processing)
    if (uploadSubmitBtn) {
        uploadSubmitBtn.addEventListener('click', () => {
            if (!videoFileInput || !videoFileInput.files || videoFileInput.files.length === 0) {
                showAlert('Bitte wähle eine Videodatei aus.', 'danger');
                return;
            }
            
            const videoFile = videoFileInput.files[0];
            if (!videoFile.type.startsWith('video/')) {
                showAlert('Bitte wähle eine gültige Videodatei aus.', 'danger');
                return;
            }
            
            // Create form data
            const formData = new FormData();
            formData.append('video_file', videoFile);
            
            // Disable button and show progress
            uploadSubmitBtn.disabled = true;
            uploadSubmitBtn.innerHTML = '<span class="spinner-border spinner-border-sm me-2"></span>Verarbeite...';
            uploadProgressContainer.classList.remove('d-none');
            uploadStatus.classList.remove('d-none');
            uploadStatus.textContent = 'Uploading...';
            uploadProgressBar.style.width = '10%';
            
            // Send the upload request
            fetch('/upload_video', {
                method: 'POST',
                body: formData
            })
            .then(response => response.json())
            .then(data => {
                if (data.status === 'success') {
                    // Update progress
                    uploadProgressBar.style.width = '100%';
                    uploadStatus.textContent = 'Verarbeitung abgeschlossen!';
                    
                    // Update segments info
                    segmentsInfo = data.segments_info;
                    
                    // Display results with download buttons
                    displaySegments(segmentsInfo, true);
                    
                    // Hide upload button
                    uploadVideoBtn.classList.add('d-none');
                    
                    // Close modal
                    const uploadModal = bootstrap.Modal.getInstance(document.getElementById('upload-modal'));
                    if (uploadModal) {
                        uploadModal.hide();
                    }
                    
                    // Show success message
                    showAlert(data.message, 'success');
                } else {
                    // Show error
                    uploadProgressBar.style.width = '0%';
                    uploadStatus.textContent = 'Verarbeitung fehlgeschlagen.';
                    showAlert(`Fehler: ${data.message}`);
                }
            })
            .catch(error => {
                console.error('Error uploading video:', error);
                uploadProgressBar.style.width = '0%';
                uploadStatus.textContent = 'Verarbeitung fehlgeschlagen.';
                showAlert('Ein Fehler ist beim Hochladen des Videos aufgetreten. Bitte versuche es erneut.');
            })
            .finally(() => {
                // Re-enable button
                uploadSubmitBtn.disabled = false;
                uploadSubmitBtn.innerHTML = 'Hochladen und verarbeiten';
            });
        });
    }
    
    // Handle direct video upload form (without YouTube URL)
    if (directUploadForm) {
        directUploadForm.addEventListener('submit', (e) => {
            e.preventDefault();
            
            if (!directVideoFileInput || !directVideoFileInput.files || directVideoFileInput.files.length === 0) {
                showAlert('Bitte wähle eine Videodatei aus.', 'danger');
                return;
            }
            
            const videoFile = directVideoFileInput.files[0];
            if (!videoFile.type.startsWith('video/')) {
                showAlert('Bitte wähle eine gültige Videodatei aus.', 'danger');
                return;
            }
            
            // Create form data
            const formData = new FormData();
            formData.append('video_file', videoFile);
            
            // Add transcript file if provided
            if (directTranscriptFileInput && directTranscriptFileInput.files && directTranscriptFileInput.files.length > 0) {
                formData.append('transcript_file', directTranscriptFileInput.files[0]);
            }
            
            // Disable form and show progress
            directUploadBtn.disabled = true;
            directUploadBtn.innerHTML = '<span class="spinner-border spinner-border-sm me-2"></span>Verarbeite...';
            directUploadProgressContainer.classList.remove('d-none');
            directUploadStatus.classList.remove('d-none');
            directUploadStatus.textContent = 'Uploading...';
            directUploadProgressBar.style.width = '10%';
            
            // Hide other sections
            progressSection.classList.remove('d-none');
            resultsSection.classList.add('d-none');
            updateProgress(10, 'Datei wird hochgeladen...');
            
            // Send the direct upload request
            fetch('/direct_upload', {
                method: 'POST',
                body: formData
            })
            .then(response => response.json())
            .then(data => {
                if (data.status === 'success') {
                    // Update progress
                    directUploadProgressBar.style.width = '100%';
                    directUploadStatus.textContent = 'Verarbeitung abgeschlossen!';
                    updateProgress(100, 'Verarbeitung abgeschlossen!');
                    
                    // Save session ID and segments info
                    currentSessionId = data.session_id;
                    segmentsInfo = data.segments_info;
                    
                    // Display results with download buttons
                    displaySegments(segmentsInfo, true);
                    resultsSection.classList.remove('d-none');
                    
                    // Show success message
                    showAlert(data.message, 'success');
                } else {
                    // Show error
                    directUploadProgressBar.style.width = '0%';
                    directUploadStatus.textContent = 'Verarbeitung fehlgeschlagen.';
                    updateProgress(0, 'Verarbeitung fehlgeschlagen.');
                    progressSection.classList.add('d-none');
                    showAlert(`Fehler: ${data.message}`);
                }
            })
            .catch(error => {
                console.error('Error uploading video:', error);
                directUploadProgressBar.style.width = '0%';
                directUploadStatus.textContent = 'Verarbeitung fehlgeschlagen.';
                updateProgress(0, 'Verarbeitung fehlgeschlagen.');
                progressSection.classList.add('d-none');
                showAlert('Ein Fehler ist beim Hochladen des Videos aufgetreten. Bitte versuche es erneut.');
            })
            .finally(() => {
                // Re-enable form
                directUploadBtn.disabled = false;
                directUploadBtn.innerHTML = '<i class="fas fa-upload me-1"></i> Video hochladen und verarbeiten';
            });
        });
    }
    
    // Reset upload form when modal is closed
    if (document.getElementById('upload-modal')) {
        document.getElementById('upload-modal').addEventListener('hidden.bs.modal', () => {
            if (uploadForm) {
                uploadForm.reset();
            }
            if (uploadProgressContainer) {
                uploadProgressContainer.classList.add('d-none');
            }
            if (uploadStatus) {
                uploadStatus.classList.add('d-none');
            }
        });
    }
    
    // Initialize tooltips
    if (typeof bootstrap !== 'undefined' && bootstrap.Tooltip) {
        const tooltipTriggerList = document.querySelectorAll('[data-bs-toggle="tooltip"]');
        [...tooltipTriggerList].map(tooltipTriggerEl => new bootstrap.Tooltip(tooltipTriggerEl));
    }
});

