import pickle
import os
from nltk.tokenize import word_tokenize
from django.shortcuts import render
from django.http import JsonResponse
import random
import nltk
import json
import numpy as np
from nltk import word_tokenize
from nltk.stem import WordNetLemmatizer
import tensorflow as tf
from tensorflow.keras.models import load_model
from django.views.decorators.csrf import csrf_exempt
from django.shortcuts import render, redirect
from django.contrib import messages
from django.contrib.auth.models import User
from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.decorators import login_required
import re

@login_required(login_url='login')
def home(request):
    return render(request, 'index.html')

def chatbot(request):
    return render(request, 'chatbot.html')

def register(request):
    if request.method == 'POST':
        username = request.POST['username']
        email = request.POST['email']
        password1 = request.POST['password']
        # password2 = request.POST['password2']

        if len(username) < 6:
            messages.error(request, "Username must be at least 6 characters long")
            return redirect('register')

        if not re.match(r"[^@]+@[^@]+\.[^@]+", email):
            messages.error(request, "Invalid email address")
            return redirect('register')

        if len(password1) < 8:
            messages.error(request, "Password must be at least 8 characters long")
            return redirect('register')

        if User.objects.filter(username=username).exists():
            messages.error(request, "Username already taken")
            return redirect('register')

        if User.objects.filter(email=email).exists():
            messages.error(request, "Email already taken")
            return redirect('register')

        user = User.objects.create_user(
            username=username, email=email, password=password1)
        user.save()
        return redirect('home')

    return render(request, 'register.html')


def login_view(request):
    if request.method == 'POST':
        username = request.POST['username']
        password = request.POST['password']
        user = authenticate(request, username=username, password=password)
        if user is not None:
            login(request, user)
            return redirect('home')
        else:
            messages.error(request, "Invalid username or password")

    return render(request, 'login.html')

def logout_view(request):
    logout(request)
    return redirect('home')


def update_profile(request):
    user = request.user

    if request.method == 'POST':
        username = request.POST.get('username', '')
        email = request.POST.get('email', '')
        

        if username:
            user.username = username
        if email:
            user.email = email

        user.save()

        messages.success(request, "Profile updated successfully")
        return redirect('update_profile')

    context = {
        'user': user
    }
    return render(request, 'update_profile.html', context)

def change_password(request):
    user = request.user

    if request.method == 'POST':
        password1 = request.POST.get('password1', '')
        password2 = request.POST.get('password2', '')

        if password1 or password2:
            if password1 == password2:
                user.set_password(password1)
                user.save()
                messages.success(request, "Password updated successfully")
                return redirect('update_profile')
            else:
                messages.error(request, "Passwords do not match")
                return render(request, 'change_password.html')

    return render(request, 'change_password.html')


# Load the trained model
model = load_model('chatbot_model.h5')

# Load words and classes
with open('words.pkl', 'rb') as words_file:
    words = pickle.load(words_file)

with open('classes.pkl', 'rb') as classes_file:
    classes = pickle.load(classes_file)

lemmatizer = WordNetLemmatizer()

# Load the intents.json file once and parse it
with open('intents.json', 'r') as file:
    intents_data = json.load(file)

# Helper functions


def clean_up_sentence(sentence):
    sentence_words = word_tokenize(sentence)
    sentence_words = [lemmatizer.lemmatize(
        word.lower()) for word in sentence_words]
    return sentence_words


def bow(sentence, words, show_details=True):
    sentence_words = clean_up_sentence(sentence)
    bag = [0]*len(words)
    for s in sentence_words:
        for i, w in enumerate(words):
            if w == s:
                bag[i] = 1
                if show_details:
                    print(f"found in bag: {w}")
    return np.array(bag)


def get_intent(user_input):
    p = bow(user_input, words, show_details=False)
    res = model.predict(np.array([p]))[0]
    ERROR_THRESHOLD = 0.25
    results = [[i, r] for i, r in enumerate(res) if r > ERROR_THRESHOLD]
    results.sort(key=lambda x: x[1], reverse=True)
    if results:
        return classes[results[0][0]]
    else:
        return None

# Define the chat view that handles the user input


def chat(request):
    response = ""
    links = []
    if request.method == 'POST':
        user_input = request.POST.get('message')
        intent = get_intent(user_input)

        # Find the right response and links for the predicted intent
        if intent:
            for i in intents_data['intents']:
                # Replace 'tag' with the correct key from your intents.json
                if i['name'] == intent:
                    response = random.choice(i['responses'])
                    # Check if there are links for this intent
                    if 'links' in i:
                        links = [{'title': k, 'url': v} for k, v in i['links'].items()]
                    break
        else:
            response = "I'm not sure I understand, could you rephrase?"

        # Send the response and links as JSON
        return JsonResponse({'response': response, 'links': links})

    # Render the initial chat page with no response or links
    return render(request, 'chat.html')
