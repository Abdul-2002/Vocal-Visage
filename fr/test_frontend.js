#!/usr/bin/env node

/**
 * Frontend Test Script
 * Tests the API endpoints that the frontend will use
 */

const axios = require('axios');
const fs = require('fs');
const FormData = require('form-data');

const API_BASE = 'http://localhost:8000';

async function testBackendConnection() {
    console.log('🔍 Testing backend connection...');
    try {
        const response = await axios.get(`${API_BASE}/health`);
        console.log('✅ Backend is running');
        console.log('📊 Health status:', response.data);
        return true;
    } catch (error) {
        console.log('❌ Backend connection failed:', error.message);
        return false;
    }
}

async function testChatAPI() {
    console.log('\n💬 Testing Chat API...');
    try {
        const response = await axios.post(`${API_BASE}/api/chat`, {
            message: "Hello, this is a test message",
            conversation_history: [],
            language: "en-IN"
        });
        console.log('✅ Chat API working');
        console.log('📝 Response:', response.data.response?.substring(0, 100) + '...');
        return response.data.response;
    } catch (error) {
        console.log('❌ Chat API failed:', error.response?.data || error.message);
        return null;
    }
}

async function testTTSAPI(text) {
    console.log('\n🔊 Testing TTS API...');
    try {
        const response = await axios.post(`${API_BASE}/api/text_to_speech`, {
            text: text || "This is a test message for text to speech",
            voice_name: "en-IN-AaritNeural"
        }, {
            responseType: 'blob'
        });
        console.log('✅ TTS API working');
        console.log('📊 Audio data size:', response.data.size, 'bytes');
        
        // Save test audio file
        const audioBuffer = Buffer.from(await response.data.arrayBuffer());
        fs.writeFileSync('test_audio.wav', audioBuffer);
        console.log('💾 Test audio saved as test_audio.wav');
        
        return true;
    } catch (error) {
        console.log('❌ TTS API failed:', error.response?.data || error.message);
        return false;
    }
}

async function testLipSyncAPI() {
    console.log('\n🎬 Testing Lip Sync API...');
    
    // Check if we have test files
    const testImage = '../example/image.png';
    const testAudio = 'test_audio.wav';
    
    if (!fs.existsSync(testImage)) {
        console.log('⚠️ Test image not found:', testImage);
        console.log('   Please ensure example/image.png exists');
        return false;
    }
    
    if (!fs.existsSync(testAudio)) {
        console.log('⚠️ Test audio not found:', testAudio);
        console.log('   Run TTS test first to generate test audio');
        return false;
    }
    
    try {
        const formData = new FormData();
        formData.append('image', fs.createReadStream(testImage));
        formData.append('audio', fs.createReadStream(testAudio));
        
        const response = await axios.post(`${API_BASE}/generate`, formData, {
            headers: formData.getHeaders(),
            responseType: 'blob',
            timeout: 60000 // 60 seconds timeout
        });
        
        console.log('✅ Lip Sync API working');
        console.log('📊 Video data size:', response.data.size, 'bytes');
        
        // Save test video
        const videoBuffer = Buffer.from(await response.data.arrayBuffer());
        fs.writeFileSync('test_result.mp4', videoBuffer);
        console.log('💾 Test video saved as test_result.mp4');
        
        return true;
    } catch (error) {
        console.log('❌ Lip Sync API failed:', error.response?.data || error.message);
        return false;
    }
}

async function runAllTests() {
    console.log('🚀 Starting Frontend API Tests');
    console.log('================================\n');
    
    const backendOk = await testBackendConnection();
    if (!backendOk) {
        console.log('\n❌ Backend not available. Please start the FastAPI server first.');
        process.exit(1);
    }
    
    const chatResponse = await testChatAPI();
    const ttsOk = await testTTSAPI(chatResponse);
    const lipSyncOk = await testLipSyncAPI();
    
    console.log('\n📊 Test Summary');
    console.log('================');
    console.log('Backend Health:', backendOk ? '✅' : '❌');
    console.log('Chat API:', chatResponse ? '✅' : '❌');
    console.log('TTS API:', ttsOk ? '✅' : '❌');
    console.log('Lip Sync API:', lipSyncOk ? '✅' : '❌');
    
    if (backendOk && chatResponse && ttsOk && lipSyncOk) {
        console.log('\n🎉 All tests passed! Frontend should work correctly.');
    } else {
        console.log('\n⚠️ Some tests failed. Check the backend endpoints.');
    }
    
    // Cleanup
    try {
        if (fs.existsSync('test_audio.wav')) fs.unlinkSync('test_audio.wav');
        if (fs.existsSync('test_result.mp4')) fs.unlinkSync('test_result.mp4');
        console.log('\n🧹 Cleaned up test files');
    } catch (e) {
        // Ignore cleanup errors
    }
}

// Run tests if called directly
if (require.main === module) {
    runAllTests().catch(console.error);
}

module.exports = { testBackendConnection, testChatAPI, testTTSAPI, testLipSyncAPI };
