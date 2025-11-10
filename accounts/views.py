from django.shortcuts import render
from django.http import HttpResponse

# Create your views here.
def login(request):
    return HttpResponse('here you can login')

def logout(request):
    return HttpResponse('you are logged out!')