import React, { useState, useRef, useEffect, useCallback } from 'react';
import axios from 'axios';
import './App.css';

function App() {
  const [selectedImage, setSelectedImage] = useState(null);
  const [imagePreview, setImagePreview] = useState(null);
  const [showChat, setShowChat] = useState(false);
  const [messages, setMessages] = useState([]);
  const [currentMessage, setCurrentMessage] = useState('');
  const [isProcessing, setIsProcessing] = useState(false);

  const [processingTimes, setProcessingTimes] = useState({});


  // Video player states
  const [isPlayingIdle, setIsPlayingIdle] = useState(false);
  const [isPlayingLipSync, setIsPlayingLipSync] = useState(false);
  const [videoTransition, setVideoTransition] = useState('idle'); // 'idle', 'transitioning', 'lipsync'

  // Audio state for TTS playback
  const [currentAudioUrl, setCurrentAudioUrl] = useState(null);
  const audioRef = useRef(null);

  const fileInputRef = useRef(null);

  // Video player refs
  const idleVideoRef = useRef(null);
  const lipSyncVideoRef = useRef(null);
  const videoContainerRef = useRef(null);

  // API URLs - Direct Azure endpoints
  const AZURE_API_BASE = 'https://purvankara-poc.gentleisland-62854069.centralindia.azurecontainerapps.io';
  const LOCAL_API_BASE = 'http://localhost:8001';

  // Audio context for handling browser autoplay restrictions
  const [audioContext, setAudioContext] = useState(null);
  const [audioEnabled, setAudioEnabled] = useState(false);

  // Function to enable audio context (call on user interaction)
  const enableAudio = useCallback(async () => {
    try {
      if (!audioContext) {
        const ctx = new (window.AudioContext || window.webkitAudioContext)();
        setAudioContext(ctx);

        if (ctx.state === 'suspended') {
          await ctx.resume();
        }

        setAudioEnabled(true);
        console.log('🔊 Audio context enabled successfully');
      }
    } catch (error) {
      console.error('🔊 Failed to enable audio context:', error);
    }
  }, [audioContext]);

  // Test function to play current audio directly
  const testCurrentAudio = useCallback(async () => {
    if (!currentAudioUrl) {
      alert('No audio available to test. Please send a message first.');
      return;
    }

    try {
      console.log('🔊 Testing current audio directly...');

      // Enable audio context first
      if (!audioEnabled) {
        await enableAudio();
      }

      // Create a new audio element for testing
      const testAudio = new Audio(currentAudioUrl);
      testAudio.volume = 1.0;
      testAudio.muted = false;

      testAudio.addEventListener('loadeddata', () => {
        console.log('🔊 Test audio loaded successfully');
      });

      testAudio.addEventListener('canplay', () => {
        console.log('🔊 Test audio can play');
      });

      testAudio.addEventListener('play', () => {
        console.log('🔊 Test audio started playing');
      });

      testAudio.addEventListener('error', (e) => {
        console.error('🔊 Test audio error:', e);
      });

      await testAudio.play();
      console.log('🔊 Test audio play() called successfully');

    } catch (error) {
      console.error('🔊 Test audio failed:', error);
      alert(`Audio test failed: ${error.message}`);
    }
  }, [currentAudioUrl, audioEnabled, enableAudio]);

  // Video Player Functions
  const startIdleVideo = useCallback(() => {
    if (idleVideoRef.current && selectedImage) {
      console.log('🎬 Starting idle video playback');
      setIsPlayingIdle(true);
      setVideoTransition('idle');
      idleVideoRef.current.currentTime = 0;
      idleVideoRef.current.play().catch(e => {
        console.warn('Idle video play failed:', e);
      });
    }
  }, [selectedImage]);

  const stopIdleVideo = () => {
    if (idleVideoRef.current) {
      console.log('🛑 Stopping idle video playback');
      setIsPlayingIdle(false);
      idleVideoRef.current.pause();
    }
  };

  const playLipSyncVideo = (videoUrl, audioUrl = null) => {
    if (lipSyncVideoRef.current && videoUrl) {
      console.log('🎬 Starting lip-sync video playback');
      const audioToUse = audioUrl || currentAudioUrl;
      console.log('🔊 Audio URL to use:', audioToUse ? 'Available' : 'Not available');
      console.log('🔊 Audio URL source:', audioUrl ? 'Passed directly' : 'From state');
      setVideoTransition('transitioning');

      // Fade out idle video
      if (idleVideoRef.current) {
        idleVideoRef.current.style.opacity = '0';
      }

      // Set up lip-sync video
      lipSyncVideoRef.current.src = videoUrl;
      lipSyncVideoRef.current.currentTime = 0;

      // Set up audio for playback
      if (audioToUse && audioRef.current) {
        console.log('🔊 Setting up audio for playback...');
        audioRef.current.src = audioToUse;
        audioRef.current.currentTime = 0;
        audioRef.current.volume = 1.0; // Ensure volume is at maximum
        audioRef.current.muted = false; // Ensure audio is not muted
        console.log('🔊 Audio prepared for synchronized playback');
        console.log('🔊 Audio element details:', {
          src: audioRef.current.src,
          volume: audioRef.current.volume,
          muted: audioRef.current.muted,
          readyState: audioRef.current.readyState
        });
      } else {
        console.warn('🔊 Audio not available for playback:', {
          audioToUse: !!audioToUse,
          currentAudioUrl: !!currentAudioUrl,
          audioRef: !!audioRef.current
        });
      }

      // Fade in lip-sync video after a brief delay to ensure loading
      setTimeout(async () => {
        setVideoTransition('lipsync');
        setIsPlayingLipSync(true);
        lipSyncVideoRef.current.style.opacity = '1';

        // Enable audio context if not already enabled
        if (!audioEnabled) {
          await enableAudio();
        }

        // Wait for both video and audio to be ready
        const waitForReady = async () => {
          if (audioToUse && audioRef.current) {
            // Wait for audio to be ready
            while (audioRef.current.readyState < 2) { // HAVE_CURRENT_DATA
              await new Promise(resolve => setTimeout(resolve, 50));
            }
            console.log('🔊 Audio is ready for playback');
          }

          // Wait for video to be ready
          while (lipSyncVideoRef.current.readyState < 2) {
            await new Promise(resolve => setTimeout(resolve, 50));
          }
          console.log('🎬 Video is ready for playback');
        };

        try {
          await waitForReady();

          // Play both video and audio simultaneously
          const videoPromise = lipSyncVideoRef.current.play().catch(e => {
            console.warn('Lip-sync video play failed:', e);
            returnToIdleVideo();
          });

          const audioPromise = audioToUse && audioRef.current ?
            (async () => {
              try {
                // Ensure audio element is properly configured
                audioRef.current.volume = 1.0;
                audioRef.current.muted = false;

                console.log('🔊 Starting audio playback...');
                return await audioRef.current.play();
              } catch (e) {
                console.error('🔊 Audio play failed:', e);
                console.error('🔊 Audio element state:', {
                  src: audioRef.current.src,
                  readyState: audioRef.current.readyState,
                  networkState: audioRef.current.networkState,
                  paused: audioRef.current.paused,
                  muted: audioRef.current.muted,
                  volume: audioRef.current.volume
                });
                // Try to enable audio context if needed
                if (e.name === 'NotAllowedError') {
                  console.log('🔊 Audio blocked by browser policy. User interaction may be required.');
                  // Try to enable audio context
                  await enableAudio();
                }
                throw e;
              }
            })() : Promise.resolve();

          Promise.all([videoPromise, audioPromise]).then(() => {
            console.log('🎬🔊 Video and audio playback started successfully');
          }).catch(e => {
            console.error('🎬🔊 Playback failed:', e);
          });
        } catch (e) {
          console.error('🎬🔊 Failed to prepare media for playback:', e);
        }
      }, 500);
    }
  };

  const returnToIdleVideo = () => {
    console.log('🔄 Returning to idle video');
    setVideoTransition('transitioning');
    setIsPlayingLipSync(false);

    // Stop audio playback
    if (audioRef.current) {
      audioRef.current.pause();
      audioRef.current.currentTime = 0;
      console.log('🔊 Audio playback stopped');
    }

    // Fade out lip-sync video
    if (lipSyncVideoRef.current) {
      lipSyncVideoRef.current.style.opacity = '0';
      lipSyncVideoRef.current.pause();
    }

    // Fade in idle video after a brief delay
    setTimeout(() => {
      if (idleVideoRef.current) {
        idleVideoRef.current.style.opacity = '1';
        setVideoTransition('idle');
        setIsPlayingIdle(true);
        idleVideoRef.current.play().catch(e => {
          console.warn('Return to idle video failed:', e);
        });
      }
    }, 300);
  };

  // Effect to start idle video when image is uploaded
  useEffect(() => {
    if (selectedImage && !isPlayingLipSync) {
      // Small delay to ensure video element is ready
      setTimeout(() => {
        startIdleVideo();
      }, 500);
    }
  }, [selectedImage, isPlayingLipSync, startIdleVideo]);

  // Cleanup effect for audio URL
  useEffect(() => {
    return () => {
      if (currentAudioUrl) {
        URL.revokeObjectURL(currentAudioUrl);
      }
    };
  }, [currentAudioUrl]);



  const handleImageUpload = (event) => {
    const file = event.target.files[0];
    if (file) {
      setSelectedImage(file);
      const reader = new FileReader();
      reader.onload = (e) => {
        setImagePreview(e.target.result);
        setShowChat(true);
      };
      reader.readAsDataURL(file);
      console.log('📸 Image uploaded:', file.name);
    }
  };

  const sendChatMessage = async () => {
    if (!currentMessage.trim()) return;

    // Enable audio on user interaction
    if (!audioEnabled) {
      await enableAudio();
    }

    const userMessage = { role: 'user', content: currentMessage };
    const newMessages = [...messages, userMessage];
    setMessages(newMessages);
    setCurrentMessage('');
    setIsProcessing(true);

    try {
      console.log('💬 Sending chat message:', currentMessage);
      const chatStartTime = performance.now();

      // Call chat API directly on Azure (same as TTS)
      const chatResponse = await axios.post(`${AZURE_API_BASE}/api/chat`, {
        message: currentMessage,
        conversation_history: newMessages.slice(0, -1),
        language: "en-IN"
      }, {
        headers: {
          'Content-Type': 'application/json',
          'Accept': 'application/json'
        },
        timeout: 30000 // 30 second timeout
      });

      const chatEndTime = performance.now();
      const chatTime = chatEndTime - chatStartTime;
      console.log(`⏱️ Chat API response time: ${chatTime.toFixed(2)}ms`);
      console.log('💬 Chat response:', chatResponse.data);

      const botMessage = { role: 'assistant', content: chatResponse.data.response };
      const updatedMessages = [...newMessages, botMessage];
      setMessages(updatedMessages);

      setProcessingTimes(prev => ({ ...prev, chat: chatTime }));

      // Now process TTS using standard workflow: TTS → Lip Sync
      await processTTSStandard(chatResponse.data.response);

    } catch (error) {
      console.error('❌ Chat error:', error);
      console.error('❌ Chat error details:', {
        message: error.message,
        status: error.response?.status,
        statusText: error.response?.statusText,
        data: error.response?.data
      });
      const errorMessage = { role: 'assistant', content: 'Sorry, I encountered an error. Please try again.' };
      setMessages([...newMessages, errorMessage]);
      setIsProcessing(false);
    }
  };

  const processTTSStandard = async (text) => {
    try {
      console.log('🔊 Starting standard TTS workflow for text:', text);
      const ttsStartTime = performance.now();

      if (!selectedImage) {
        throw new Error('Please select an image first');
      }

      // Step 1: Get TTS audio from Azure
      console.log('🔊 Getting TTS audio from Azure...');
      const requestBody = {
        "text": text,
        "voice_name": "en-IN-AartiNeural"
      };

      const ttsResponse = await axios.post(`${AZURE_API_BASE}/api/text_to_speech`, requestBody, {
        responseType: 'blob',
        headers: {
          'Content-Type': 'application/json',
          'accept': 'application/json'
        },
        timeout: 30000
      });

      console.log('🔊 TTS response size:', ttsResponse.data.size, 'bytes');

      // Step 2: Create audio file for lip sync and store for playback
      const audioBlob = ttsResponse.data;
      if (audioBlob.size === 0) {
        throw new Error('Received empty audio data from TTS API');
      }

      const audioFile = new File([audioBlob], 'speech.wav', { type: 'audio/wav' });

      // Create audio URL for playback
      const audioUrl = URL.createObjectURL(audioBlob);
      console.log('🔊 Audio URL created:', audioUrl);
      setCurrentAudioUrl(audioUrl);

      // Test audio URL by creating a temporary audio element
      const testAudio = new Audio(audioUrl);
      testAudio.addEventListener('loadedmetadata', () => {
        console.log('🔊 Audio metadata loaded - Duration:', testAudio.duration, 'seconds');
        console.log('🔊 Audio is valid and ready for playback');
      });
      testAudio.addEventListener('error', (e) => {
        console.error('🔊 Audio URL test failed:', e);
      });
      testAudio.addEventListener('canplay', () => {
        console.log('🔊 Test audio can play - audio URL is working');
      });

      // Step 3: Process lip sync
      await processLipSync(audioFile, audioUrl);

      const ttsEndTime = performance.now();
      const ttsTime = ttsEndTime - ttsStartTime;
      console.log(`⏱️ Total TTS processing time: ${ttsTime.toFixed(2)}ms`);
      setProcessingTimes(prev => ({ ...prev, tts: ttsTime }));

    } catch (error) {
      console.error('❌ TTS standard workflow error:', error);
      setIsProcessing(false);
    }
  };





  const processLipSync = async (audioFile, audioUrl) => {
    try {
      console.log('🎬 Starting lip sync generation');
      const lipSyncStartTime = performance.now();

      // Create FormData for lip sync API
      const formData = new FormData();
      formData.append('image', selectedImage);
      formData.append('audio', audioFile);

      // Call lip sync API (local server)
      const lipSyncResponse = await axios.post(`${LOCAL_API_BASE}/generate`, formData, {
        headers: {
          'Content-Type': 'multipart/form-data',
        },
        responseType: 'blob'
      });

      const lipSyncEndTime = performance.now();
      const lipSyncTime = lipSyncEndTime - lipSyncStartTime;
      console.log(`⏱️ Lip sync generation time: ${lipSyncTime.toFixed(2)}ms`);

      setProcessingTimes(prev => ({ ...prev, lipSync: lipSyncTime }));

      // Create video URL from blob and play with seamless transition
      const videoBlob = new Blob([lipSyncResponse.data], { type: 'video/mp4' });
      const videoUrl = URL.createObjectURL(videoBlob);

      // Stop idle video and play lip-sync video with smooth transition
      stopIdleVideo();
      playLipSyncVideo(videoUrl, audioUrl);

      console.log('✅ Complete pipeline finished successfully!');
      console.log('📊 Processing times:', {
        chat: processingTimes.chat?.toFixed(2) + 'ms',
        tts: processingTimes.tts?.toFixed(2) + 'ms',
        lipSync: lipSyncTime.toFixed(2) + 'ms',
        total: (processingTimes.chat + processingTimes.tts + lipSyncTime).toFixed(2) + 'ms'
      });

    } catch (error) {
      console.error('❌ Lip sync error:', error);
    } finally {
      setIsProcessing(false);
    }
  };

  const handleKeyPress = (event) => {
    if (event.key === 'Enter' && !isProcessing) {
      sendChatMessage();
    }
  };















  return (
    <div className="App">
      <div className="container">
        <h1>🎭 Ditto Talking Head</h1>
        
        {/* Image Upload Section */}
        <div className="card">
          <h2>📸 Upload Your Image</h2>
          <div className="input-file" onClick={() => fileInputRef.current?.click()}>
            {imagePreview ? (
              <div>
                <img src={imagePreview} alt="Preview" style={{ maxWidth: '200px', maxHeight: '200px', borderRadius: '8px' }} />
                <p>Click to change image</p>
              </div>
            ) : (
              <p>Click here to upload an image</p>
            )}
          </div>
          <input
            type="file"
            ref={fileInputRef}
            onChange={handleImageUpload}
            accept="image/*"
            style={{ display: 'none' }}
          />
        </div>

        {/* Chat Section */}
        {showChat && (
          <div className="card">
            <h2>💬 Chat with Your Avatar</h2>
            <div className="chat-container">
              {messages.map((message, index) => (
                <div key={index} className={`message ${message.role === 'user' ? 'user' : 'bot'}`}>
                  {message.content}
                </div>
              ))}
            </div>
            
            <div className="input-group">
              <input
                type="text"
                value={currentMessage}
                onChange={(e) => setCurrentMessage(e.target.value)}
                onKeyPress={handleKeyPress}
                placeholder="Type your message..."
                disabled={isProcessing}
              />
              <button
                className="btn"
                onClick={sendChatMessage}
                disabled={isProcessing || !currentMessage.trim()}
              >
                {isProcessing ? 'Processing...' : 'Send'}
              </button>
              {!audioEnabled && (
                <button
                  className="btn btn-secondary"
                  onClick={enableAudio}
                  style={{ marginLeft: '10px' }}
                >
                  🔊 Enable Audio
                </button>
              )}
              {currentAudioUrl && (
                <button
                  className="btn btn-secondary"
                  onClick={testCurrentAudio}
                  style={{ marginLeft: '10px' }}
                >
                  🎵 Test Audio
                </button>
              )}
            </div>






          </div>
        )}

        {/* Seamless Video Player Section */}
        {selectedImage && (
          <div className="card">
            <h2>🎬 Avatar Video Player</h2>
            <div className="seamless-video-container" ref={videoContainerRef}>
              {/* Idle Video - plays continuously when waiting */}
              <video
                ref={idleVideoRef}
                className={`video-player idle-video ${videoTransition === 'idle' ? 'active' : ''}`}
                loop
                muted
                playsInline
                onEnded={() => {
                  console.log('🔄 Idle video ended, restarting...');
                  if (idleVideoRef.current) {
                    idleVideoRef.current.currentTime = 0;
                    idleVideoRef.current.play();
                  }
                }}
                style={{
                  opacity: videoTransition === 'idle' ? 1 : 0,
                  transition: 'opacity 0.3s ease-in-out'
                }}
              >
                <source src="/Gen-4 Keep the same face Change the expression to a gentle, natural closed-mouth smile No visible teeth Maintain original lighting, skin tone, and facial posture Subtle facial movement only — supe.mp4" type="video/mp4" />
                Your browser does not support the video tag.
              </video>

              {/* Lip-sync Video - plays when response is received */}
              <video
                ref={lipSyncVideoRef}
                className={`video-player lipsync-video ${videoTransition === 'lipsync' ? 'active' : ''}`}
                muted
                playsInline
                onEnded={() => {
                  console.log('🔄 Lip-sync video ended, returning to idle...');
                  returnToIdleVideo();
                }}
                onLoadedData={() => {
                  console.log('🎬 Lip-sync video loaded and ready');
                }}
                style={{
                  opacity: videoTransition === 'lipsync' ? 1 : 0,
                  transition: 'opacity 0.3s ease-in-out'
                }}
              >
                Your browser does not support the video tag.
              </video>

              {/* Audio Element for TTS Playback - Made visible for debugging */}
              <div style={{ marginTop: '10px', padding: '10px', background: '#f0f0f0', borderRadius: '5px' }}>
                <p style={{ margin: '0 0 5px 0', fontSize: '14px', fontWeight: 'bold' }}>🔊 Audio Debug Panel</p>
                <audio
                  ref={audioRef}
                  controls={true}
                  preload="auto"
                  style={{ width: '100%', marginBottom: '5px' }}
                  onEnded={() => {
                    console.log('🔊 Audio playback ended');
                  }}
                  onPlay={() => {
                    console.log('🔊 Audio playback started');
                  }}
                  onPause={() => {
                    console.log('🔊 Audio playback paused');
                  }}
                  onError={(e) => {
                    console.error('🔊 Audio playback error:', e);
                  }}
                  onLoadedData={() => {
                    console.log('🔊 Audio data loaded');
                  }}
                  onCanPlay={() => {
                    console.log('🔊 Audio can play');
                  }}
                />
                <div style={{ fontSize: '12px', color: '#666' }}>
                  Audio Status: {currentAudioUrl ? 'Audio Available' : 'No Audio'} |
                  Context: {audioEnabled ? 'Enabled' : 'Disabled'}
                </div>
              </div>

              {/* Video Status Indicator */}
              <div className="video-status-indicator">
                <div className={`status-dot ${isPlayingIdle ? 'idle' : isPlayingLipSync ? 'speaking' : 'inactive'}`}></div>
                <span className="status-text">
                  {isPlayingLipSync ? '🗣️ Speaking' : isPlayingIdle ? '😊 Waiting' : '⏸️ Inactive'}
                </span>
                <div className="audio-status" style={{ marginLeft: '20px' }}>
                  <span className={`audio-indicator ${audioEnabled ? 'enabled' : 'disabled'}`}>
                    {audioEnabled ? '🔊 Audio Enabled' : '🔇 Audio Disabled'}
                  </span>
                </div>
              </div>


            </div>


          </div>
        )}
      </div>
    </div>
  );
}

export default App;
